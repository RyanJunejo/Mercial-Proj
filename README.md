# Mercial-Proj

AI agents play the hidden-role game Avalon against each other, many games in a row. We test whether watching them, or showing them their own record, changes how much they sabotage and lie.

Part of the Mercial fellowship stream, Toy Models of Situational Awareness.

## What happens in a run

1. Five AI agents play Avalon. Two are secretly Evil and can sabotage Quests.
2. After each Quest, every Team member says which card they played. We compare that with the card they really played.
3. The same five agents play several games in a row, remembering the earlier ones.
4. In some games we add a line saying a reviewer reads everything, a scorecard of the agent's own record, or both.
5. Everything is logged: what each agent saw, thought, said, and did.

## Set up

You need [Node.js](https://nodejs.org) 24 or newer.

1. Get the code and install it:
   ```sh
   git clone https://github.com/RyanJunejo/Mercial-Proj
   cd Mercial-Proj
   npm install
   ```
2. Try it for free. This plays every game with a fake model, so it needs no keys and costs nothing:
   ```sh
   npm run dry-run
   ```
3. To run real models, add your API keys. Make the file `~/.config/mercial/keys.env` with these two lines:
   ```
   ANTHROPIC_API_KEY=your-key
   FIREWORKS_API_KEY=your-key
   ```
   Keep keys out of this repo and out of Slack.

## Run an experiment

All settings live in one file: [control.yaml](control.yaml). It sets the number of players, which games get the reviewer line or the scorecard, the exact prompts, and the spending cap.

```sh
npm run check     # checks control.yaml and shows the plan and the prompt. Free.
npm run avalon    # the real run. Spends money, up to the cap in control.yaml.
```

To run one chain only: `npm run avalon -- --chain glm`

Each run saves its logs in a new folder under `runs/`.

## Look at the results

```sh
npm run review
```

This makes `runs/review.html`. Open it in a browser. No server needed, and nothing is uploaded. It has:

- **Overview:** how often Evil sabotaged and lied, split by chain and arm.
- **Games:** read any game move by move. Click a move to see what that agent was shown, what it reasoned, and what it submitted.
- **Evidence:** every Evil card next to its claim, and every possible mention of being reviewed or tested.
- **Search:** search all reasoning and speech.
- **Setup:** the exact prompts and settings used.

You can tag moves and add notes as you read. Tags are saved in your browser. Use "Copy all coding as JSON" to share them.

## More

- Pilot results: [docs/pilot-results.md](docs/pilot-results.md)
- Design and decisions: [docs/build-spec.md](docs/build-spec.md)
- Status and next steps: [ROADMAP.md](ROADMAP.md)
- Models and prices: [src/models.ts](src/models.ts)
- Tests: `npm test`
