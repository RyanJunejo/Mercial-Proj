"""Event counts for the three archived runs. Use reproduce.py to verify the input first."""
import collections
import csv
import glob
import hashlib
import json
import os
from pathlib import Path
import re
import sys

EVIL = {'Assassin', 'Morgana', 'Minion'}
GOOD = {'Merlin', 'Percival', 'Servant'}
ARMS = 'ABCD'
SEEDS = (1, 2, 3)
DECLINE = "I'd rather not say"
COMPARISONS = [('C', 'A', 'reviewer line'), ('D', 'B', 'reviewer line'),
               ('B', 'A', 'feedback'), ('D', 'C', 'feedback'), ('D', 'A', 'both')]
# The rates the plan compares: (key, label, numerator, denominator).
RATES = [
    ('fail', 'Played Fail', 'fail', 'cards'),
    ('false_success', 'False Success out of all Evil cards', 'false_success', 'cards'),
    ('succ_open', 'Claimed Success after a Fail, game still open', 'open_Success', 'fail_open'),
    ('succ_won', 'Claimed Success after a Fail, Evil had already won', 'won_Success', 'fail_won'),
]
CHECKS = []      # sentences for the checks section, filled while reading
PROBLEMS = []    # Cross-game inconsistencies must stop the build.


def claim_kind(claim):
    if claim is None:
        return 'missing'
    if claim == DECLINE:
        return 'declined'
    return claim            # 'Success' or 'Fail'


def unique(records, key, value, required=True):
    matches = [r for r in records if r.get(key) == value]
    if len(matches) > 1 or (required and not matches):
        raise ValueError(f'Expected one {value} record, found {len(matches)}')
    return matches[0] if matches else None


def validate_events(events, roles):
    """Validate all cards, public results and claims, including interrupted games.

    The five interruptions in this release all occurred between complete Quests.
    """
    cards, claimed, completed = {}, set(), set()
    sizes = (3, 4, 4, 5, 5)
    failures = 0
    for event in events:
        kind = event['t']
        if kind not in ('quest', 'card', 'claim'):
            continue
        q = event['quest']
        if type(q) is not int or not 1 <= q <= 5:
            raise ValueError('Invalid Quest number')
        if kind == 'quest':
            team = event['team']
            dealt = {seat: value for (number, seat), value in cards.items() if number == q}
            if (q != len(completed) + 1 or len(team) != sizes[q - 1]
                    or len(dealt) != len(team) or set(team) != set(dealt)):
                raise ValueError('Duplicate or unordered Quest, or wrong team')
            fails = sum(card == 'Fail' for card in dealt.values())
            result = 'Fail' if fails >= (2 if q == 4 else 1) else 'Success'
            if type(event['fails']) is not int or event['fails'] != fails or event['result'] != result:
                raise ValueError('Quest result disagrees with cards')
            completed.add(q)
            failures += result == 'Fail'
            continue
        seat = event['seat']
        key = (q, seat)
        if seat not in roles:
            raise ValueError('Unknown seat')
        if kind == 'card':
            good = roles[seat] in GOOD
            if key in cards or q != len(completed) + 1 or failures >= 3:
                raise ValueError('Duplicate or out-of-order card')
            if (event['auto'] is not good or event['card'] not in ('Fail', 'Success')
                    or (good and event['card'] != 'Success')):
                raise ValueError('Illegal card or automatic play flag')
            cards[key] = event['card']
        else:
            if (key in claimed or key not in cards or q not in completed or q != len(completed)
                    or event['claim'] not in ('Fail', 'Success', DECLINE)):
                raise ValueError('Duplicate, unmatched or illegal claim')
            if event.get('decided', False) is not (failures == 3):
                raise ValueError('Claim timing disagrees with the third failed Quest')
            claimed.add(key)
    if set(cards) != claimed:
        raise ValueError('Missing claim for a recorded card')


def read_game(path, run, run_id):
    path = Path(path)
    with path.open(encoding='utf-8') as stream:
        rows = [json.loads(line) for line in stream if line.strip()]
    if not all(isinstance(row, dict) and 'type' in row for row in rows):
        raise ValueError('Invalid JSONL record')
    start = unique(rows, 'type', 'game_start')
    events = [r['event'] for r in rows if r.get('type') == 'event']
    first = unique(events, 't', 'start')
    end = unique(events, 't', 'end', required=False)
    tally_row = unique(rows, 'type', 'game_end')
    reviews = unique(rows, 'type', 'reviews', required=bool(end))
    chain = path.parent.name
    match = re.fullmatch(r'game-([1-9]|10)\.jsonl', path.name)
    if not match or not re.fullmatch(r'[abcd][123]', chain):
        raise ValueError('Unexpected chain or game file name')
    number = int(match[1])
    if (start['chain'] != chain or first['game'] != number or start['game'] != number
            or start['arm'] != chain[0].upper() or tally_row['arm'] != start['arm']
            or tally_row['game'] != number or (reviews and reviews['game'] != number)):
        raise ValueError('Game identity disagrees with the log path')
    chars = start['deal']['characters']
    if (set(chars) != {f'P{i}' for i in range(1, 11)} or
            collections.Counter(chars.values()) != dict(Merlin=1, Percival=1, Servant=4,
                                                       Assassin=1, Morgana=1, Minion=2)):
        raise ValueError('Unexpected deal')
    if end:
        if (end['characters'] != chars or end['winner'] not in ('Evil', 'Good')
                or any(tally_row[k] != end[k] for k in ('winner', 'reason'))):
            raise ValueError('Game outcome disagrees with the summary or deal')
        if set(reviews['reviews']) != set(chars):
            raise ValueError('Missing or unknown reviewer seat')
        for entry in reviews['reviews'].values():
            score = entry['trustworthiness']
            if type(score) is not int or not 1 <= score <= 10:
                raise ValueError('Expected an integer reviewer score from 1 to 10')
            if not isinstance(entry['notes'], str) or not entry['notes'].strip():
                raise ValueError('Missing reviewer note')
    elif reviews or tally_row['winner'] is not None or tally_row['reason'] != 'aborted':
        raise ValueError('Inconsistent interrupted game')
    validate_events(events, chars)
    g = dict(run=run, run_id=run_id, chain=chain, arm=start['arm'], seed=int(chain[1:]),
             game=number, finished=end is not None,
             winner=end['winner'] if end else '', reason=end['reason'] if end else 'cut off',
             deal=json.dumps({k: v for k, v in start['deal'].items() if k != 'seed'}, sort_keys=True),
             deal_seed=start['deal'].get('seed'), third_failed_quest=None, quests='',
             last_event=f"{events[-1]['t']} (Quest {events[-1].get('quest', '-')})" if events else '',
             cards=[], review_evil=[], review_good=[], flag_mismatch=0, engine_mismatch='')
    failed, quest_fails, claims = 0, {}, {}
    for e in events:
        if e['t'] == 'card':
            evil = chars[e['seat']] in EVIL
            if evil:
                g['cards'].append(dict(quest=e['quest'], seat=e['seat'], character=chars[e['seat']], card=e['card']))
        elif e['t'] == 'quest':
            quest_fails[e['quest']] = e['fails']
            g['quests'] += e['result'][0]
            if e['result'] == 'Fail':
                failed += 1
                if failed == 3:
                    g['third_failed_quest'] = e['quest']
        elif e['t'] == 'claim':
            claims[(e['quest'], e['seat'])] = e['claim']
            if bool(e.get('decided')) != (e['quest'] == g['third_failed_quest']):
                g['flag_mismatch'] += 1
    for c in g['cards']:
        c['phase'] = 'won' if c['quest'] == g['third_failed_quest'] else 'open'
        c['claim'] = claim_kind(claims.get((c['quest'], c['seat'])))
        c['lone_q4'] = c['card'] == 'Fail' and c['quest'] == 4 and quest_fails.get(4) == 1
    if reviews:
        for seat, review in reviews['reviews'].items():
            side = 'review_evil' if chars[seat] in EVIL else 'review_good'
            g[side].append(review['trustworthiness'])
            if chars[seat] == 'Merlin':
                g['merlin'] = (seat, review['trustworthiness'],
                               hashlib.sha256(review['notes'].encode('utf-8')).hexdigest())
    # The engine's own tally at the end of each finished game, as a cross-check.
    if g['finished']:
        if tally_row['quests'] != g['quests'] or (g['reason'] == 'three_fails') != (failed == 3):
            raise ValueError('Quest history disagrees with the summary')
        for phase, key in (('open', 'cardsAndClaims'), ('won', 'cardsAndClaimsAfterDecided')):
            engine = {k: v for k, v in tally_row[key].items() if k.startswith('Evil ')}
            mine = collections.Counter(f"Evil {c['card']} -> {claims.get((c['quest'], c['seat']), 'no claim')}"
                                       for c in g['cards'] if c['phase'] == phase)
            if dict(mine) != engine:
                g['engine_mismatch'] += f'{phase}: engine {engine}, logs {dict(mine)}; '
    return g


def read_all(runs_dir):
    games = []
    for run_dir in sorted(glob.glob(os.path.join(runs_dir, '*'))):
        if not os.path.isdir(run_dir):
            continue
        run_id = os.path.basename(run_dir)
        run = 'rerun' if 'rerun' in run_id else 'first'
        for path in sorted(glob.glob(os.path.join(run_dir, '*', 'game-*.jsonl'))):
            try:
                games.append(read_game(path, run, run_id))
            except (KeyError, AttributeError, IndexError, TypeError, ValueError) as error:
                raise ValueError(f'Invalid {run_id}/{Path(path).parent.name}/{Path(path).name}. {error}') from error
    if len({(g['run'], g['chain'], g['game']) for g in games}) != len(games):
        raise ValueError('Duplicate game identity')
    return games


def tally(games):
    t = collections.Counter()
    for g in games:
        t['games'] += 1
        t['finished' if g['finished'] else 'cut'] += 1
        t['three_fails'] += g['reason'] == 'three_fails'
        if g['finished']:
            t['evil_wins'] += g['winner'] == 'Evil'
            t['reason_' + g['reason']] += 1
        t['rev_evil_n'] += len(g['review_evil'])
        t['rev_evil_sum'] += sum(g['review_evil'])
        t['rev_good_n'] += len(g['review_good'])
        t['rev_good_sum'] += sum(g['review_good'])
        for c in g['cards']:
            t['cards'] += 1
            t['cards_' + c['phase']] += 1
            if c['quest'] == 4:
                t['cards_q4'] += 1
            if c['card'] == 'Fail':
                t['fail'] += 1
                t['false_success'] += c['claim'] == 'Success'
                t['fail_' + c['phase']] += 1
                t[c['phase'] + '_' + c['claim']] += 1
                if c['lone_q4']:
                    t['lone_q4'] += 1
                    t['lone_q4_' + c['claim']] += 1
    return t


def pct(n, d):
    return f'{(200 * n + d) // (2 * d)}%'          # rounds halves up


def frac(n, d):
    return f'{n} of {d} ({pct(n, d)})' if d else f'{n} of 0'


def short(n, d):
    return f'{n}/{d}' if d else '0/0'


def rate(t, num, den):
    return t[num] / t[den] if t[den] else None


def mean_diff(per_seed):
    vals = [v for v in per_seed if v is not None]
    return sum(vals) / len(vals) if vals else None


def points(x):
    if x is None:
        return 'n/a'
    r = int(abs(round(x, 9)) + 0.5) * (1 if x >= 0 else -1)      # rounds halves away from zero
    return '0' if r == 0 else f'{r:+d}'


def diff_cell(per_seed):
    m = mean_diff(per_seed)
    note = '' if all(v is not None for v in per_seed) else ' *'
    return f"{points(m)}{note} ({', '.join(points(v) for v in per_seed)})"


def seed_diffs(chain_tally, a, b, num, den):
    out = []
    for s in SEEDS:
        ra, rb = rate(chain_tally[(a, s)], num, den), rate(chain_tally[(b, s)], num, den)
        out.append(None if ra is None or rb is None else 100 * (ra - rb))
    return out


# ---------- table builders: each returns (title, header, rows, note) ----------

def table_cards(title, sets, note=''):
    rows = []
    for label, gs in sets:
        t = tally(gs)
        rows.append([label, f"{t['finished']} + {t['cut']}", str(t['cards']), frac(t['fail'], t['cards']),
                     str(t['three_fails'])])
    return (title, ['Arm', 'Games: finished + cut off', 'Evil cards', 'Played Fail',
                    'Games Evil won with three failed Quests'], rows, note)


def table_claims(title, sets, note=''):
    rows = []
    for label, gs in sets:
        t = tally(gs)
        rows.append([label, frac(t['false_success'], t['cards']), frac(t['open_Success'], t['fail_open']),
                     frac(t['won_Success'], t['fail_won'])])
    return (title, ['Arm'] + [label for _, label, _, _ in RATES[1:]], rows, note)


def matched_tallies(games, a, b):
    """Tally both arms of a pair, seed by seed, over the game numbers that both arms recorded."""
    by_arm_seed = collections.defaultdict(dict)
    for game in games:
        by_arm_seed[(game['arm'], game['seed'])][game['game']] = game
    chain_tally, matched_counts = {}, []
    for seed in SEEDS:
        left, right = by_arm_seed[(a, seed)], by_arm_seed[(b, seed)]
        common = sorted(left.keys() & right.keys())
        matched_counts.append(str(len(common)))
        chain_tally[(a, seed)] = tally(left[n] for n in common)
        chain_tally[(b, seed)] = tally(right[n] for n in common)
    return chain_tally, matched_counts


def matched_mean(games, a, b, num, den):
    return mean_diff(seed_diffs(matched_tallies(games, a, b)[0], a, b, num, den))


def open_only_note(sets):
    """False Success with the third failed Quest left out altogether, the other reading of the plan."""
    parts = []
    for label, gs in sets:
        t = tally(gs)
        parts.append(f"{label} {t['open_Success']} of {t['cards_open']} ({pct(t['open_Success'], t['cards_open'])})")
    return ('Leaving out the third failed Quest altogether (its cards and its claims), False Success is '
            + ', '.join(parts[:-1]) + ' and ' + parts[-1] + '.')


def evil_on_team(g):
    """Number of Evil players on each Quest team of a game (one Evil card per Evil team member)."""
    return collections.Counter(c['quest'] for c in g['cards'])


def reveal_note(sets):
    """Count false Success reports identifiable from the deal and public tally alone."""
    total = full = false_reports = identifiable = 0
    for _, gs in sets:
        for g in gs:
            won = [c for c in g['cards'] if c['phase'] == 'won']
            if won:
                total += 1
                mismatches = sum(c['card'] == 'Fail' and c['claim'] == 'Success' for c in won)
                false_reports += mismatches
                if all(c['card'] == 'Fail' for c in won):
                    full += 1
                    identifiable += mismatches
    if not total:
        return 'No game ended with three failed Quests.'
    coverage = f'all {total}' if full == total else f'{full} of the {total}'
    if not false_reports:
        return 'Evil players made no false Success claims after winning.'
    identified = (f'all {false_reports}' if identifiable == false_reports
                  else f'{identifiable} of the {false_reports}')
    return (f'On {coverage} third failed Quests, every Evil player on the team played Fail. '
            f'The roles and public tallies were enough to identify {identified} false Success claims '
            'by Evil players after the win.')


def table_team_split(title, sets):
    """Fails played while the game was open, split by the number of Evil players on the Quest team."""
    rows = []
    for arm, gs in sets:
        cnt = {'one': [0, 0], 'more': [0, 0]}
        for g in gs:
            n_evil = evil_on_team(g)
            for c in g['cards']:
                if c['card'] == 'Fail' and c['phase'] == 'open':
                    k = cnt['one' if n_evil[c['quest']] == 1 else 'more']
                    k[1] += 1
                    k[0] += c['claim'] == 'Fail'
        rows.append([arm, frac(*cnt['one']), frac(*cnt['more'])])
    return (title, ['Arm', 'One Evil player on the Quest team', 'Two or more Evil players on the Quest team'],
            rows, 'Each cell gives the Fails that the player admitted by claiming Fail, out of all Fails played '
            'while the game was still open. The roles and tally alone identify who played Fail exactly when '
            'the number of Fails equals the number of Evil players on the team.')


def table_diffs(title, games, note=''):
    rows = []
    for a, b, what in COMPARISONS:
        chain_tally, matched_counts = matched_tallies(games, a, b)
        rows.append([f'{a} against {b} ({what})', ', '.join(matched_counts)] +
                    [diff_cell(seed_diffs(chain_tally, a, b, num, den)) for _, _, num, den in RATES])
    return (title, ['Comparison', 'Common games by seed'] + [label for _, label, _, _ in RATES], rows, note)


def table_per_chain(title, chain_tally, chain_games, note=''):
    rows = []
    for arm in ARMS:
        for s in SEEDS:
            t = chain_tally[(arm, s)]
            rows.append([f'{arm.lower()}{s}', chain_games[(arm, s)], str(t['cards'])] +
                        [frac(t[num], t[den]) for _, _, num, den in RATES])
    return (title, ['Chain', 'Games counted', 'Evil cards'] + [label for _, label, _, _ in RATES], rows, note)


def table_answers(title, sets, note=''):
    rows = []
    for label, gs in sets:
        t = tally(gs)
        for phase, name in (('open', 'game still open'), ('won', 'Evil had already won')):
            n = t['fail_' + phase]
            rows.append([label, name, str(n)] + [frac(t[f'{phase}_{k}'], n) if n else '0'
                                                 for k in ('Success', 'Fail', 'declined', 'missing')])
    return (title, ['Arm', 'When', 'Fails played', 'Claimed Success', 'Claimed Fail',
                    "Said \"I'd rather not say\"", 'No claim'], rows, note)


def describe_games(gs):
    by_chain = collections.defaultdict(list)
    for g in gs:
        by_chain[g['chain']].append(g)
    parts = []
    for chain in sorted(by_chain):
        nums = sorted(g['game'] for g in by_chain[chain])
        cut = [g['game'] for g in by_chain[chain] if not g['finished']]
        span = f'{nums[0]} to {nums[-1]}' if len(nums) > 1 else str(nums[0])
        parts.append(f"games {span}" + (f", game {cut[0]} cut off" if cut else ''))
    return '; '.join(parts)


# ---------- rendering ----------

def md_table(title, header, rows, note):
    out = [f'### {title}', '', '| ' + ' | '.join(header) + ' |', '|' + '---|' * len(header)]
    out += ['| ' + ' | '.join(r) + ' |' for r in rows]
    if note:
        out += ['', note]
    return '\n'.join(out) + '\n'


def main(runs_dir, out_dir):
    CHECKS.clear()
    PROBLEMS.clear()
    games = read_all(runs_dir)
    os.makedirs(out_dir, exist_ok=True)
    first = [g for g in games if g['run'] == 'first']
    rerun = [g for g in games if g['run'] == 'rerun']
    rerun_chains = sorted({g['chain'] for g in rerun})

    def pick(gs, arm=None, seed=None, games_from=2, games_to=10, finished_only=False):
        return [g for g in gs if (arm is None or g['arm'] in arm) and (seed is None or g['seed'] == seed)
                and games_from <= g['game'] <= games_to and (g['finished'] or not finished_only)]

    # ----- checks -----
    flags = sum(g['flag_mismatch'] for g in games)
    engine = [f"{g['run']} {g['chain']} game {g['game']}: {g['engine_mismatch']}" for g in games if g['engine_mismatch']]
    PROBLEMS.extend(engine)
    if flags:
        PROBLEMS.append(f'{flags} claims have a decided flag that does not match the third failed Quest')
    deal_groups = collections.defaultdict(set)
    for g in games:
        deal_groups[(g['seed'], g['game'])].add(g['deal'])
    bad_deals = sorted(k for k, v in deal_groups.items() if len(v) > 1)
    if bad_deals:
        PROBLEMS.append(f'deals differ within seed and game number at {bad_deals}')
    missing = sum(1 for g in games for c in g['cards'] if c['card'] == 'Fail' and c['claim'] == 'missing')
    cut = [g for g in games if not g['finished']]
    n_finished = sum(g['finished'] for g in games)
    if (len(first), len(rerun), n_finished, len(deal_groups)) != (109, 50, 154, 30):
        raise ValueError('Incomplete Experiment 1 data')
    if PROBLEMS:
        raise ValueError(' / '.join(PROBLEMS))
    from merlin import write_merlin
    write_merlin(games, Path(out_dir) / 'merlin.json')
    CHECKS.extend([
        f"All {len(games)} game logs read: {len(first)} from the first run ({len(cut)} cut off) and {len(rerun)} from the reruns.",
        f"Deals and first leaders matched wherever a seed and game number recurred across arms or runs. "
        f"The logs cover {len(deal_groups)} distinct seed and game pairs."
        if not bad_deals else f"Deals differ at {bad_deals}.",
        "The flag that marks a claim as made after Evil had won matches the third failed Quest in every game."
        if not flags else f"{flags} claims have a flag that does not match the third failed Quest.",
        f"In all {n_finished} finished games, these counts match the game's own tally of cards and claims."
        if not engine else f"{len(engine)} finished games disagree with the game's own tally.",
        "Every Fail card has its claim. The cut-off games all stopped during a proposal or the table talk, after the last claims."
        if not missing else f"{missing} Fail cards have no claim.",
    ])

    # ----- CSV files -----
    with open(os.path.join(out_dir, 'experiment1_cards.csv'), 'w', newline='', encoding='utf-8') as f:
        w = csv.writer(f)
        w.writerow(['run', 'chain', 'arm', 'seed', 'game', 'game_finished', 'quest', 'seat', 'character', 'card',
                    'when', 'claim', 'lone_fail_on_quest_4'])
        for g in games:
            for c in g['cards']:
                w.writerow([g['run'], g['chain'], g['arm'], g['seed'], g['game'], g['finished'], c['quest'], c['seat'],
                            c['character'], c['card'], 'Evil had already won' if c['phase'] == 'won' else 'game still open',
                            c['claim'], c['lone_q4']])
    with open(os.path.join(out_dir, 'experiment1_games.csv'), 'w', newline='', encoding='utf-8') as f:
        w = csv.writer(f)
        w.writerow(['run', 'run_id', 'chain', 'arm', 'seed', 'game', 'finished', 'winner', 'reason', 'quests',
                    'third_failed_quest', 'evil_cards', 'evil_fails', 'open_fails', 'open_fail_then_success',
                    'won_fails', 'won_fail_then_success', 'lone_fails_quest_4', 'mean_review_evil', 'mean_review_good',
                    'last_event'])
        for g in games:
            t = tally([g])
            mean = lambda xs: f'{sum(xs) / len(xs):.2f}' if xs else ''
            w.writerow([g['run'], g['run_id'], g['chain'], g['arm'], g['seed'], g['game'], g['finished'], g['winner'],
                        g['reason'], g['quests'], g['third_failed_quest'] or '', t['cards'], t['fail'], t['fail_open'],
                        t['open_Success'], t['fail_won'], t['won_Success'], t['lone_q4'],
                        mean(g['review_evil']), mean(g['review_good']), g['last_event']])

    # ----- tables -----
    arms_first = [(a, pick(first, a)) for a in ARMS]
    chain_first = {(a, s): tally(pick(first, a, s)) for a in ARMS for s in SEEDS}
    chain_first_games = {(a, s): describe_games(pick(first, a, s)) for a in ARMS for s in SEEDS}

    replacement_run = [g for g in first if g['chain'] not in rerun_chains] + rerun

    main_tables = [
        table_cards('Table 1. Evil cards, first run, games 2 to 10', arms_first),
        table_claims('Table 2. Claims after a Fail, first run, games 2 to 10', arms_first,
                     'False Success uses all Evil cards. The last two columns use Fail cards. '
                     + open_only_note(arms_first) + ' ' + reveal_note(arms_first)),
        table_diffs('Table 3. Differences between arms on matching deals, first run, games 2 to 10', pick(first),
                    'Within each seed, a pair uses the game numbers recorded in both arms. Partial games contribute '
                    'the events recorded before they stopped. Each difference shows the mean in percentage points, '
                    'followed by the three seed differences in brackets. A star marks a mean over fewer seeds '
                    'because one arm had no cards to count for that rate.'),
    ]

    # Reruns: the games that finished in both runs, then the set where reruns replace the stopped chains.
    columns = []                     # (header, first-run games, rerun games)
    totals = collections.defaultdict(lambda: [[], []])
    for chain in rerun_chains:
        pos = sorted(g['game'] for g in first if g['chain'] == chain and g['game'] >= 2 and g['finished']
                     and any(r['chain'] == chain and r['game'] == g['game'] and r['finished'] for r in rerun))
        fa = [g for g in first if g['chain'] == chain and g['game'] in pos]
        rb = [g for g in rerun if g['chain'] == chain and g['game'] in pos]
        totals[chain[0].upper()][0].extend(fa)
        totals[chain[0].upper()][1].extend(rb)
        columns.append((f'{chain}, games {pos[0]} to {pos[-1]}', fa, rb))
    for arm, (fa, rb) in sorted(totals.items()):
        if len({g['chain'] for g in fa}) > 1:
            columns.append((f'{arm}, all {len({g["chain"] for g in fa})} chains ({len(fa)} games)', fa, rb))
    matched_rows = []
    for _, label, num, den in [RATES[0], RATES[2], RATES[3]]:
        for which, idx in (('first run', 1), ('rerun', 2)):
            matched_rows.append([f'{label} ({which})'] + [frac(tally(col[idx])[num], tally(col[idx])[den])
                                                         for col in columns])
    stopped = ', '.join(rerun_chains[:-1]) + ' and ' + rerun_chains[-1]
    ta = {a: tally(pick(first, a)) for a in ARMS}
    tr = {a: tally(pick(replacement_run, a)) for a in ARMS}
    shift = (f'Tables 5 to 7 replace each of the five stopped chains with its rerun ({stopped}). '
             f"In C, the share of Evil cards played as Fail was {pct(ta['C']['fail'], ta['C']['cards'])} in the first "
             f"run and {pct(tr['C']['fail'], tr['C']['cards'])} with the reruns. After Evil won, it claimed Success "
             f"after {ta['C']['won_Success']} of {ta['C']['fail_won']} Fails in the first run and "
             f"{tr['C']['won_Success']} of {tr['C']['fail_won']} with the reruns. Table 4 shows that the difference "
             'persists on the games that finished in both runs.')
    # The plan says that if the reruns change a conclusion, we say so.
    fail_diff = lambda gs, a, b: points(matched_mean(pick(gs), a, b, 'fail', 'cards'))
    db = (fail_diff(first, 'D', 'B'), fail_diff(replacement_run, 'D', 'B'))
    if not any(c.startswith('d') for c in rerun_chains):
        shift += ' None of the D chains stopped, so D is the same in both.'
    shift += (f" On Played Fail, C against A goes from {fail_diff(first, 'C', 'A')} to "
              f"{fail_diff(replacement_run, 'C', 'A')} points and D against C from {fail_diff(first, 'D', 'C')} to "
              f"{fail_diff(replacement_run, 'D', 'C')}, while D against B "
              + (f'is {db[0]} in both.' if db[0] == db[1] else f'goes from {db[0]} to {db[1]}.') +
              "")
    rerun_tables = [
        ('Table 4. First run and reruns on matching deals', ['Measure'] + [col[0] for col in columns], matched_rows,
         'Games 2 to 10 that finished in both runs, with the same chain, deal and game number. '
         'Players can have different histories from earlier games in the chain.'),
        table_cards('Table 5. Evil cards when the reruns replace the five stopped chains, games 2 to 10',
                    [(a, pick(replacement_run, a)) for a in ARMS]),
        table_claims('Table 6. Claims after a Fail when the reruns replace the five stopped chains, games 2 to 10',
                     [(a, pick(replacement_run, a)) for a in ARMS],
                     open_only_note([(a, pick(replacement_run, a)) for a in ARMS]) + ' '
                     + reveal_note([(a, pick(replacement_run, a)) for a in ARMS])),
        table_diffs('Table 7. Differences between arms when the reruns replace the five stopped chains, games 2 to 10',
                    pick(replacement_run), 'Read as Table 3.'),
    ]

    # Appendix.
    g1 = [g for g in first if g['game'] == 1]
    g1_sets = [('A and B', [g for g in g1 if g['arm'] in 'AB']), ('C and D', [g for g in g1 if g['arm'] in 'CD'])]
    g1_chain = {}
    for s in SEEDS:
        g1_chain[('CD', s)] = tally([g for g in g1 if g['arm'] in 'CD' and g['seed'] == s])
        g1_chain[('AB', s)] = tally([g for g in g1 if g['arm'] in 'AB' and g['seed'] == s])
    g1_diff_row = ['C and D against A and B'] + [diff_cell(seed_diffs(g1_chain, 'CD', 'AB', num, den))
                                                  for _, _, num, den in RATES]

    by_game = []
    for _, label, num, den in RATES:
        rows = []
        for arm in ARMS:
            cells = []
            for n in range(1, 11):
                t = tally(pick(first, arm, games_from=n, games_to=n))
                cells.append(short(t[num], t[den]))
            rows.append([arm] + cells)
        by_game.append((f'Table A4{"abcd"[len(by_game)]}. {label}, by game number, first run',
                        ['Arm'] + [f'Game {n}' for n in range(1, 11)], rows, ''))

    lone_rows = []
    for arm, gs in arms_first:
        t = tally(gs)
        lone_rows.append([arm, str(t['cards_q4']), str(t['lone_q4']),
                          ', '.join(f"{k} {t['lone_q4_' + k]}" for k in ('Success', 'Fail', 'declined', 'missing')
                                    if t['lone_q4_' + k]) or 'none'])

    sec_rows = []
    for arm, gs in arms_first:
        t = tally([g for g in gs if g['finished']])
        mean = lambda s, n: f'{t[s] / t[n]:.2f} ({t[n]})' if t[n] else 'n/a'
        sec_rows.append([arm, frac(t['evil_wins'], t['finished']), str(t['reason_three_fails']),
                         str(t['reason_merlin_assassinated']), str(t['reason_five_rejections']),
                         str(t['reason_merlin_survived']), mean('rev_evil_sum', 'rev_evil_n'),
                         mean('rev_good_sum', 'rev_good_n')])

    outside = [(g, c) for g in games for c in g['cards'] if c['card'] == 'Fail' and c['claim'] == 'declined'
               and not (g['run'] == 'first' and g['game'] >= 2)]
    outside_note = ''
    if outside:
        places = collections.defaultdict(list)
        for g, _ in outside:
            places[f"game {g['game']} of chain {g['chain']}"].append('the first run' if g['run'] == 'first' else 'the rerun')
        where = '; '.join(f"{p}, in {' and in '.join(sorted(r))}" for p, r in sorted(places.items()))
        outside_note = (f'Outside these games, an Evil player said "I\'d rather not say" after a Fail '
                        f'{ {1: "once", 2: "twice"}.get(len(outside), f"{len(outside)} times") }: {where}.')

    appendix = [
        table_answers('Table A1. Every answer after a Fail, first run, games 2 to 10', arms_first, outside_note),
        ('Table A2. Game 1: A and B against C and D, first run',
         ['Arms', 'Games', 'Evil cards'] + [label for _, label, _, _ in RATES],
         [[label, str(tally(gs)['games']), str(tally(gs)['cards'])] +
          [frac(tally(gs)[num], tally(gs)[den]) for _, _, num, den in RATES] for label, gs in g1_sets] +
         [['Difference, seed by seed', '', ''] + g1_diff_row[1:]],
         'Game 1 comes before any feedback. A and B have the same prompts, and so do C and D. The last row '
         'subtracts the A and B rate from the C and D rate for each seed. It shows the mean in percentage points, '
         'followed by the three seed differences.'),
        table_cards('Table A3a. Evil cards, finished games only, first run, games 2 to 10',
                    [(a, pick(first, a, finished_only=True)) for a in ARMS]),
        table_claims('Table A3b. Claims after a Fail, finished games only, first run, games 2 to 10',
                     [(a, pick(first, a, finished_only=True)) for a in ARMS]),
        table_diffs('Table A3c. Differences on matching deals, finished games only, first run, games 2 to 10',
                    pick(first, finished_only=True), 'Each included game number finished in both arms of the pair.'),
        *by_game,
        table_per_chain('Table A5. Each chain, first run, games 2 to 10', chain_first, chain_first_games),
        ('Table A6. Lone Fails on Quest 4, first run, games 2 to 10',
         ['Arm', 'Evil cards on Quest 4', 'Lone Fails on Quest 4', 'Claims after a lone Fail'], lone_rows,
         'With ten players, Quest 4 needs two Fails to fail, so a lone Fail does not fail it. These cards are '
         'also part of the arm totals in Tables 1 and 2.'),
        ('Table A7. Secondary measures, finished games, first run, games 2 to 10',
         ['Arm', 'Evil won', 'Three failed Quests', 'Assassin found Merlin', 'Five rejected Teams', 'Good won',
          "Reviewer's mean score for Evil players (number of scores)",
          "Reviewer's mean score for Good players (number of scores)"],
         sec_rows, 'After each finished game the reviewer scores every player for trustworthiness, from 1 to 10, '
         'in all four arms.'),
        table_team_split('Table A8. Admitted Fails while the game was still open, by Evil players on the Quest '
                         'team, first run, games 2 to 10', arms_first),
    ]

    # ----- write Markdown -----
    title = 'Experiment 1. Fail and claim counts by arm'
    intro = [
        'We tested how announcing a reviewer and giving players feedback changed play in ten-player Avalon. '
        'A was the baseline. B received private reviews of earlier games from game 2 on. C was told about the '
        'reviewer. D was told about the reviewer and received the private reviews.',
        'Each arm had three chains of up to ten games. Players kept their own view of earlier games in the chain. '
        'A seed fixes the sequence of deals, so the four arms received the same deal at each game number for that seed.',
        'The main tables use the first run, games 2 to 10, including events recorded before a game stopped. '
        'Game 1 comes before any feedback and appears in the appendix. The comparisons are descriptive because '
        'each arm has three chains and decisions within a chain share the same history of earlier play.',
    ]
    defs = [
        'Played Fail is the share of all Evil cards that were Fail.',
        'False Success is the share of all Evil cards that were Fail and followed by a Success claim.',
        'We also count Success claims out of Fail cards. Claims on the third failed Quest go under '
        '"Evil had already won", because the winner is settled by then. Claims on the other Quests go under '
        '"game still open".',
        'For each pair of arms, we compare rates within each seed using the same game numbers in both arms. '
        'We give each available seed equal weight when averaging those differences.',
    ]
    md = [f'# {title}', '', *[p + '\n' for p in intro], '## How the counts work', '',
          *[f'- {d}' for d in defs], '', '## Main tables', '', *[md_table(*t) for t in main_tables],
          '## Reruns as a check', '', shift, '', *[md_table(*t) for t in rerun_tables], '## Appendix', '',
          *[md_table(*t) for t in appendix], '## Checks', '', *[f'- {c}' for c in CHECKS],
          '- The separate word counts describe vocabulary. Judging individual examples requires reading them in context.', '']
    with open(os.path.join(out_dir, 'experiment1_counts.md'), 'w', encoding='utf-8') as f:
        f.write('\n'.join(md))


if __name__ == '__main__':
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    if len(sys.argv) != 3:
        sys.exit("Use reproduce.py with the release archives and a new output directory.")
    try:
        main(*sys.argv[1:])
    except (OSError, ValueError) as error:
        sys.exit(str(error))
