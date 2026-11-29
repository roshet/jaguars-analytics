/* Generated from the Pydantic SelfScoutReport model by npm run gen:types. Do not edit. */

export type Team = string;
export type Season = number;
export type BuiltAt = string;
export type DataThrough = string;
export type Games = number;
export type Snaps = number;
export type NeutralSnaps = number;
/**
 * Buckets with enough snaps to test; the tells' correction is for this many
 */
export type BucketsTested = number;
export type TeamsInLeague = number;
/**
 * Median across teams this season, so one team's accuracy has a yardstick
 */
export type LeagueMedianAccuracy = number;
export type Season1 = number;
export type Snaps1 = number;
export type PassRate = number;
/**
 * 1 = most readable of 32 by league-wide habits
 */
export type RankLeague = number;
/**
 * 1 = most readable of 32 once its own earlier games are known
 */
export type RankFilm = number;
export type AccuracyLeague = number;
/**
 * Log-loss the offense's own film saves over league habits
 */
export type FilmGain = number;
export type Readability = Readability1[];
export type DownGroup = string;
export type Look = string;
export type Snaps2 = number;
export type Passes = number;
export type Observed = number;
/**
 * Pass rate shrunk toward the league expectation
 */
export type Estimate = number;
export type Low = number;
export type High = number;
/**
 * What the league model expected on these exact snaps
 */
export type Expected = number;
/**
 * The league expectation is outside the 80% interval
 */
export type Departs = boolean;
/**
 * How often league-odds calls would stray this far
 */
export type PChance = number;
/**
 * p_chance corrected for every bucket tested (Holm)
 */
export type PAdjusted = number;
export type Status = "tell" | "watch" | "none";
export type Lean = string;
export type Sentence = string;
export type Tells = Tell[];
/**
 * Heatmap columns, most-used first
 */
export type Looks = string[];
/**
 * Heatmap rows, in down order
 */
export type DownGroups = string[];
export type DownGroup1 = string;
export type Look1 = string;
export type Snaps3 = number;
export type Observed1 = number;
export type Expected1 = number;
/**
 * Shrunk like a tell's estimate; the heatmap tints by this
 */
export type Estimate1 = number;
export type Heatmap = Cell[];
export type Week = number;
export type Gameday = string;
export type Opponent = string;
export type Home = boolean;
export type Snaps4 = number;
export type PassRate1 = number;
export type Expected2 = number;
export type AccuracyLeague1 = number;
export type ByGame = GameRow[];
export type K = number;

export interface SelfScoutReport {
  team: Team;
  season: Season;
  built_at: BuiltAt;
  data_through: DataThrough;
  games: Games;
  snaps: Snaps;
  neutral_snaps: NeutralSnaps;
  buckets_tested: BucketsTested;
  teams_in_league: TeamsInLeague;
  league_median_accuracy: LeagueMedianAccuracy;
  readability: Readability;
  tells: Tells;
  looks: Looks;
  down_groups: DownGroups;
  heatmap: Heatmap;
  by_game: ByGame;
  k: K;
}
export interface Readability1 {
  season: Season1;
  snaps: Snaps1;
  pass_rate: PassRate;
  rank_league: RankLeague;
  rank_film: RankFilm;
  accuracy_league: AccuracyLeague;
  film_gain: FilmGain;
}
export interface Tell {
  down_group: DownGroup;
  look: Look;
  snaps: Snaps2;
  passes: Passes;
  observed: Observed;
  estimate: Estimate;
  low: Low;
  high: High;
  expected: Expected;
  departs: Departs;
  p_chance: PChance;
  p_adjusted: PAdjusted;
  status: Status;
  lean: Lean;
  sentence: Sentence;
}
export interface Cell {
  down_group: DownGroup1;
  look: Look1;
  snaps: Snaps3;
  observed: Observed1;
  expected: Expected1;
  estimate: Estimate1;
}
export interface GameRow {
  week: Week;
  gameday: Gameday;
  opponent: Opponent;
  home: Home;
  snaps: Snaps4;
  pass_rate: PassRate1;
  expected: Expected2;
  accuracy_league: AccuracyLeague1;
}
