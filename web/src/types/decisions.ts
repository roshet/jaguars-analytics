/* Generated from the Pydantic DecisionReport model by npm run gen:types. Do not edit. */

export type Team = string;
export type Season = number;
export type BuiltAt = string;
export type DataThrough = string;
export type CloseCall = number;
export type Decisions = number;
export type Agree = number;
export type Close = number;
export type Against = number;
export type Cost = number;
export type GoRateWhenGo = number | null;
export type LeagueGoRateWhenGo = number | null;
export type RankCost = number;
/**
 * 1 = goes for it most often when it should
 */
export type RankGoRate = number | null;
export type TeamsInLeague = number;
export type Week = number;
export type Gameday = string;
export type Opponent = string;
export type Decisions1 = number;
export type Against1 = number;
export type Cost1 = number;
export type ByGame = GameRow[];
export type Week1 = number;
export type Opponent1 = string;
export type Qtr = number;
/**
 * Time left in the quarter, "12:41"
 */
export type Clock = string;
/**
 * The team's lead (negative: trailing) before the snap
 */
export type Margin = number;
export type Down = number;
export type Ydstogo = number;
export type Yardline100 = number;
/**
 * "own 25", "opp 42", "midfield"
 */
export type Field = string;
export type Choice = "go" | "fg" | "punt";
export type Best = "go" | "fg" | "punt";
export type WpGo = number | null;
export type WpFg = number | null;
export type WpPunt = number | null;
export type PConvert = number | null;
export type PMake = number | null;
/**
 * Win probability the choice gave up against the best option
 */
export type Cost2 = number;
/**
 * How far the best option was ahead of the next one
 */
export type Edge = number;
export type Verdict = "agree" | "close" | "disagree";
export type Description = string;
/**
 * The calls the model disagreed with, costliest first
 */
export type Biggest = Decision[];
export type All = Decision[];
export type Team1 = string;
export type Decisions2 = number;
export type Cost3 = number;
/**
 * Went for it when the model favoured going by 1+ point
 */
export type GoRateWhenGo1 = number | null;
/**
 * 1 = least win probability given up
 */
export type RankCost1 = number;
export type League = TeamRow[];

export interface DecisionReport {
  team: Team;
  season: Season;
  built_at: BuiltAt;
  data_through: DataThrough;
  close_call: CloseCall;
  decisions: Decisions;
  agree: Agree;
  close: Close;
  against: Against;
  cost: Cost;
  go_rate_when_go: GoRateWhenGo;
  league_go_rate_when_go: LeagueGoRateWhenGo;
  rank_cost: RankCost;
  rank_go_rate: RankGoRate;
  teams_in_league: TeamsInLeague;
  by_game: ByGame;
  biggest: Biggest;
  all: All;
  league: League;
}
export interface GameRow {
  week: Week;
  gameday: Gameday;
  opponent: Opponent;
  decisions: Decisions1;
  against: Against1;
  cost: Cost1;
}
export interface Decision {
  week: Week1;
  opponent: Opponent1;
  qtr: Qtr;
  clock: Clock;
  margin: Margin;
  down: Down;
  ydstogo: Ydstogo;
  yardline_100: Yardline100;
  field: Field;
  choice: Choice;
  best: Best;
  wp_go: WpGo;
  wp_fg: WpFg;
  wp_punt: WpPunt;
  p_convert: PConvert;
  p_make: PMake;
  cost: Cost2;
  edge: Edge;
  verdict: Verdict;
  description: Description;
}
export interface TeamRow {
  team: Team1;
  decisions: Decisions2;
  cost: Cost3;
  go_rate_when_go: GoRateWhenGo1;
  rank_cost: RankCost1;
}
