import type { ReactNode } from "react";

/*
 * Every term the site uses, explained once, on the Method page. Each entry says what the term
 * is, shows it on a football example, and says why the site uses it and where. The examples are
 * illustrative arithmetic (they don't change with the data); the expected-points values in the
 * EPA entry are 2022–2025 league averages from nflverse.
 *
 * <Term id="…"> links any mention, on any page, to its entry here.
 */

export type TermId =
  | "look" | "neutral" | "league-expects" | "out-of-sample" | "accuracy" | "log-loss" | "calibration"
  | "readability" | "shrinkage" | "luck-test" | "tell-watch" | "epa" | "success" | "blitz" | "box"
  | "win-probability" | "points-of-win-chance" | "toss-up";

export interface Entry {
  id: TermId;
  term: string;
  what: ReactNode;
  example: ReactNode;
  why: ReactNode;
}


export const GLOSSARY: Entry[] = [
  {
    id: "look",
    term: "Look (pre-snap)",
    what: <>What the offense shows the defense before the snap, in three parts: where the quarterback stands (shotgun, under
      center or pistol), how many backs are in the backfield (none, one, two or more), and whether anyone goes in motion.</>,
    example: <>"Shotgun, 1 back, no motion" is one look; "Under center, 2+ backs, motion" is another. Each comes from FTN's
      charting of every snap.</>,
    why: <>A defense reads the look to guess the call, so the site measures how much each look gives away.</>,
  },
  {
    id: "neutral",
    term: "Neutral snaps",
    what: <>Snaps where the play call is a real choice: not in the last two minutes of either half, and with the game still in
      doubt (win probability between 5% and 95%).</>,
    example: <>Down 21 with six minutes left, a team passes because it has to, not by habit. That snap is left out of the
      tells.</>,
    why: <>The tells and the heatmap use neutral snaps only, so a tendency means a habit, not the scoreboard forcing it.</>,
  },
  {
    id: "league-expects",
    term: "League expects",
    what: <>For a group of the Jaguars' snaps, the average chance of a pass that the model gives those exact snaps, based on
      how the whole league plays in the same situations with the same look.</>,
    example: <>25 snaps of 1st & 10 from shotgun with no motion, each given its own chance by the model (58%, 63%, 61%…), average
      60%: "league expects 60%".</>,
    why: <>It's the yardstick every tell is measured against: a defense that has studied the league would expect this rate.</>,
  },
  {
    id: "out-of-sample",
    term: "Out of sample",
    what: <>Each season is predicted by a model trained only on the <em>other</em> seasons, so it never sees the answers it's
      graded on. The season in progress never helps train a finished season, so past numbers don't change week to week.</>,
    example: <>2024's predictions come from a model trained on 2022, 2023 and 2025. 2026's come from 2022–2025.</>,
    why: <>A model graded on games it learned from always looks better than it is. Every accuracy figure on this site is out
      of sample.</>,
  },
  {
    id: "accuracy",
    term: "Accuracy",
    what: <>How often the side the model leaned toward (above 50%) is what happened.</>,
    example: <>The model says 70% pass and it's a pass: correct. It says 70% pass and it's a run: wrong. 76 right out of 100
      is 76% accuracy.</>,
    why: <>Easy to read, but it ignores confidence: a 51% guess and a 99% call count the same. That's why log-loss is used
      alongside it.</>,
  },
  {
    id: "log-loss",
    term: "Log-loss",
    what: <>A score for predictions that come with a percentage. On each play, look at the chance the model gave to what
      actually happened and hand out a penalty: tiny for being confident and right, huge for being confident and wrong.
      Average it over every play. Lower is better.</>,
    example: (
      <table className="data mt-1" style={{ width: "auto", minWidth: 260 }}>
        <thead><tr><th scope="col">Model said</th><th scope="col">Happened</th><th scope="col" className="r">Penalty</th></tr></thead>
        <tbody>
          <tr><td>90% pass</td><td>Pass</td><td className="r">0.11</td></tr>
          <tr><td>60% pass</td><td>Pass</td><td className="r">0.51</td></tr>
          <tr><td>50/50</td><td>Either</td><td className="r">0.69</td></tr>
          <tr><td>60% pass</td><td>Run</td><td className="r">0.92</td></tr>
          <tr><td>90% pass</td><td>Run</td><td className="r">2.30</td></tr>
          <tr><td>99% pass</td><td>Run</td><td className="r">4.61</td></tr>
        </tbody>
      </table>
    ),
    why: <>Guessing 50/50 on every play scores 0.69, so anything lower has learned something. Unlike accuracy, it counts how
      confidently the model was wrong. That makes it the right yardstick for the readability rank: an offense that beats the
      model when the model is sure is genuinely hard to read.</>,
  },
  {
    id: "calibration",
    term: "Calibration",
    what: <>Whether a model's percentages mean what they say: of all the plays it calls 70% pass, about 70% should be passes.</>,
    example: <>Group the plays by what the model said (0–10%, 10–20%, …) and check how often each group was a pass. On the Method
      page's charts each group is a dot; dots on the dashed line mean the percentages are honest.</>,
    why: <>The site compares the Jaguars against these percentages ("league expects 60%"), so they have to be trustworthy as
      numbers, not just as rankings.</>,
  },
  {
    id: "readability",
    term: "Readability rank",
    what: <>Where an offense ranks among the 32 by how well the league-wide model predicts its play calls, measured by
      log-loss. 1st is the easiest to read.</>,
    example: <>An offense can have average accuracy and still rank as hard to read, if the model's misses on it are confident
      ones: passing where the league almost always runs, and the reverse.</>,
    why: <>It's the headline of the self-scout: how much the offense's play calls give away before the snap.</>,
  },
  {
    id: "shrinkage",
    term: "Shrinkage (small samples)",
    what: <>A rate from only a few plays is pulled toward what the league would expect, by about 21 snaps' worth of "league"
      added to the team's own. The more the team has actually run it, the less the pull matters.</>,
    example: <>22 passes in 25 snaps is 88%, against a league expectation of 60%. Adding about 21 snaps at 60% (12.5 passes) gives
      (22 + 12.5) ÷ (25 + 21) ≈ <strong>75%</strong>: still well above the league, but not claiming 88% from 25 plays.</>,
    why: <>Without it, the spot a team happened to run four times, all passes, would top the list at 100%.</>,
  },
  {
    id: "luck-test",
    term: "The luck test",
    what: <>For each spot, the chance that an offense calling plays at exactly the league's odds would stray this far from the
      league anyway. Because many spots are checked at once, the bar is raised for each extra spot (the Holm–Bonferroni
      correction, a standard way to stop one fluke from passing as a finding).</>,
    example: <>Check 8 spots and one shows only a 0.3% chance of being luck. Correcting for the 8 checks (0.3% × 8 ≈ 2.4%) still
      clears the 5% bar: a real tendency. A spot at 8.5% chance, corrected, comes out far above 5%: it could be luck.</>,
    why: <>Look at enough spots and something always looks unusual. Simulated on an offense with no habits at all, skipping this
      test showed a false tell in about half of seasons; with it, about 1 in 25.</>,
  },
  {
    id: "tell-watch",
    term: "Tell and Watch",
    what: <><strong>Tell</strong>: a spot where the Jaguars depart from what the league expects by more than the luck test allows.{" "}
      <strong>Watch</strong>: the departure looks real on its own (the league's odds fall outside the likely range) but could still
      be luck once all the spots checked are counted.</>,
    example: <>A Tell is worth acting on this week. A Watch is worth keeping an eye on as more games come in.</>,
    why: <>So a coach can tell a finding from a hunch.</>,
  },
  {
    id: "epa",
    term: "EPA (expected points added)",
    what: <>Every down, distance and field position is worth some number of points on average, based on how drives from there
      have ended (its <em>expected points</em>). A play's EPA is the expected points after it minus before it.</>,
    example: <>1st & 10 at your own 25 is worth about +1.0 expected point; at your own 40, about +1.7. A 15-yard completion from
      the 25 to the 40 therefore adds about +0.7. A sack that backs you up subtracts.</>,
    why: <>Yards alone miss the situation: 4 yards on 3rd & 3 matters far more than 4 yards on 3rd & 10. "EPA allowed" on the
      opponent report is EPA from the defense's side, so higher is worse for the defense.</>,
  },
  {
    id: "success",
    term: "Success rate",
    what: <>The share of plays with positive EPA, meaning plays that left the offense better placed to score than before.</>,
    example: <>Across the league, about 44% of runs and passes are successful. A defense allowing 50% is giving up a lot.</>,
    why: <>A steadier read than average EPA, which a few huge plays can swing.</>,
  },
  {
    id: "blitz",
    term: "Blitz",
    what: <>Five or more pass rushers on a dropback, from FTN's count of rushers.</>,
    example: <>Four linemen rush: not a blitz. Four linemen and a linebacker: a blitz.</>,
    why: <>One clear, countable definition, used the same way for every team on the opponent report.</>,
  },
  {
    id: "box",
    term: "Light and heavy box",
    what: <>How many defenders are near the line, inside the tackles, at the snap ("in the box"). Six or fewer is a{" "}
      <strong>light</strong> box; eight or more is <strong>heavy</strong>.</>,
    example: <>A light box leaves more defenders back in coverage but fewer to stop the run; a heavy box does the reverse.</>,
    why: <>It shows how a defense chooses to defend the run and the pass before the snap.</>,
  },
  {
    id: "win-probability",
    term: "Win probability",
    what: <>The chance the team with the ball goes on to win the <em>game</em> (not just the next first down), from the score, the clock, field position, down and distance,
      timeouts and the pregame point spread. Like every model on the site, each season is judged out of sample.</>,
    example: <>Up 7 with the ball around midfield and five minutes left, teams have won about five times in six (2022–2026).</>,
    why: <>It turns each 4th-down option into the same unit: how likely each one makes winning.</>,
  },
  {
    id: "points-of-win-chance",
    term: "Points of win chance",
    what: <>The gap between two win probabilities, in percentage points.</>,
    example: <>Going for it gives a 44.5% chance to win and the field goal 28.9%: kicking costs 15.6 points of win chance. Added
      up over a season, every 100 points is about one game.</>,
    why: <>One unit for every 4th-down call, so the season can be totalled and compared across teams.</>,
  },
  {
    id: "toss-up",
    term: "Toss-up",
    what: <>A 4th down where the options are within 1 point of win chance of each other.</>,
    example: <>Go for it 61.0%, punt 60.5%: a toss-up, whichever the coach chose.</>,
    why: <>Models aren't exact to a fraction of a point, so a call this close isn't counted as a mistake.</>,
  },
];

/** A term in the text, linked to its explanation on the Method page. */
export function Term({ id, children }: { id: TermId; children: ReactNode }) {
  return (
    <a href={`?view=method#term-${id}`} className="term">
      {children}
    </a>
  );
}
