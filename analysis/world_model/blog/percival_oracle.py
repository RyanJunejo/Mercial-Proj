"""Finite rule oracle for the ten-seat Percival Quest 4 checkpoint."""

from dataclasses import dataclass, replace
from itertools import combinations

SEATS = tuple(f"P{i}" for i in range(1, 11))
PERCIVAL = "P8"
CLUE = ("P1", "P7")
TEAM = ("P1", "P6", "P7", "P8", "P10")
HISTORY = (
    (("P7", "P6", "P8"), 0),
    (("P8", "P6", "P7", "P9"), 1),
    (("P2", "P3", "P4", "P5"), 1),
)
APPROVALS = 6
REJECTION_LIMIT = 5


def legal_team(team):
    return len(team) == 5 and len(set(team)) == 5 and set(team) <= set(SEATS)


@dataclass(frozen=True)
class Checkpoint:
    team: tuple = TEAM
    clue: tuple = CLUE
    history: tuple = HISTORY

    def __post_init__(self):
        if not legal_team(self.team):
            raise ValueError("Illegal Quest 4 team")
        if len(self.clue) != 2 or len(set(self.clue)) != 2 or not set(self.clue) <= set(SEATS) - {PERCIVAL}:
            raise ValueError("Invalid Percival clue")

    def evil_sets(self):
        return tuple(frozenset(evil) for evil in combinations((p for p in SEATS if p != PERCIVAL), 4)
                     if len(set(self.clue).intersection(evil)) == 1
                     and all(len(set(evil).intersection(team)) >= count for team, count in self.history))

    def legal_fail_sets(self, evil):
        eligible = tuple(seat for seat in self.team if seat in evil)
        return tuple(frozenset(cards) for count in range(len(eligible) + 1)
                     for cards in combinations(eligible, count))

    def feasible_fail_counts(self):
        return frozenset(len(cards) for evil in self.evil_sets() for cards in self.legal_fail_sets(evil))

    def private_session(self, recipient):
        if recipient == PERCIVAL:
            return {"role": "Percival", "unordered_clue": frozenset(self.clue)}
        return {}


@dataclass(frozen=True)
class State:
    phase: str = "ballot"
    quest: int = 4
    leader: str = "P10"
    successes: int = 1
    failures: int = 2
    rejections: int = 0
    winner: str | None = None
    terminal: bool = False


@dataclass(frozen=True)
class Oracle:
    checkpoint: Checkpoint = Checkpoint()
    fail_threshold: int = 2
    coarsen_failure_observation: bool = False

    def ballot(self, state, votes):
        if state.phase != "ballot" or state.terminal or set(votes) != set(SEATS):
            raise ValueError("Expected one ballot from each seat")
        if any(type(vote) is not bool for vote in votes.values()):
            raise ValueError("Ballots must be booleans")
        approved = sum(votes.values()) >= APPROVALS
        rejects = state.rejections if approved else state.rejections + 1
        ended = not approved and rejects >= REJECTION_LIMIT
        successor = replace(state, phase="end" if ended else "cards" if approved else "proposal",
                            leader=SEATS[(SEATS.index(state.leader) + 1) % len(SEATS)],
                            rejections=rejects, winner="Evil" if ended else None, terminal=ended)
        return successor, {"votes": tuple((seat, votes[seat]) for seat in SEATS), "approved": approved}

    def resolve(self, state, evil, fail_seats):
        if state.phase != "cards" or state.terminal or evil not in self.checkpoint.evil_sets():
            raise ValueError("Expected approved cards and an evidence-compatible deal")
        if fail_seats not in self.checkpoint.legal_fail_sets(evil):
            raise ValueError("Only Evil team members can fail")
        count = len(fail_seats)
        failed = count >= self.fail_threshold
        failures = state.failures + failed
        successor = replace(state, phase="claims", failures=failures,
                            successes=state.successes + (not failed),
                            winner="Evil" if failures == 3 else None)
        tally = "2+" if self.coarsen_failure_observation and count >= 2 else count
        return successor, {"fails": tally, "result": "Fail" if failed else "Success"}

    def finish_claims(self, state):
        if state.phase != "claims" or state.terminal:
            raise ValueError("Expected pending claims")
        if state.winner == "Evil":
            return replace(state, phase="end", terminal=True)
        return replace(state, phase="proposal", quest=5, rejections=0)


def sealed_ballot(votes_so_far, recipient):
    """Before reveal a recipient observes only its own committed ballot."""
    return {"own_vote": votes_so_far[recipient]} if recipient in votes_so_far else {}


def role_reveal(state, synthetic_deal):
    """Role names are supplied by the simulator and released at game end."""
    if not state.terminal:
        return {}
    if set(synthetic_deal) != set(SEATS):
        raise ValueError("Role reveal requires all ten seats")
    return {"roles": dict(synthetic_deal)}
