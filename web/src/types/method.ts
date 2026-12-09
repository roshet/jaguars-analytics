/* Generated from the Pydantic MethodReport model by npm run gen:types. Do not edit. */

export type BuiltAt = string;
export type Season = number;
export type Games = number;
export type Plays = number;
export type FtnCharted = number;
export type Participation = number;
export type Coverage = SeasonCoverage[];
export type Name = string;
export type Title = string;
export type Severity = "error" | "warn";
export type Status = "ok" | "warn" | "fail";
export type Summary = string;
export type Why = string;
export type Audit = AuditCheck[];
export type Snaps = number;
export type Seasons = number[];
export type PassRate = number;
export type K = number;
export type Name1 = string;
export type LogLoss = number;
export type Brier = number;
export type Accuracy = number;
export type Models = ModelScore[];
export type Season1 = number;
export type BaselineAccuracy = number;
export type LeagueAccuracy = number;
export type LeagueLogLoss = number;
export type BySeason = SeasonScore[];
export type Predicted = number;
export type Observed = number;
export type N = number;
export type Calibration = CalibrationBin[];
export type Sims = number;
/**
 * Share of no-habit seasons with a bucket outside the 80% range
 */
export type Uncorrected = number;
/**
 * Share with a bucket that also passes the chance test
 */
export type Corrected = number;
export type Plays1 = number;
export type LogLoss1 = number;
export type LogLossNflverse = number;
export type Calibration1 = CalibrationBin[];
export type Decisions1 = number;
export type LeagueGoRateWhenGo = number;
export type CloseCall = number;
export type HandoverSeconds = number[];
export type Week = number;
export type Opponent = string;
export type Qtr = number;
export type Clock = string;
export type Margin = number;
export type Ydstogo = number;
export type Field = string;
export type KickYards = number | null;
export type Choice = "go" | "fg" | "punt";
export type Best = "go" | "fg" | "punt";
export type Cost = number;
export type Description = string;
/**
 * Chance it works (convert, or make the kick); None for a punt
 */
export type Chance = number | null;
export type WinIfYes = number | null;
export type WinIfNo = number | null;
/**
 * A punt: where the other team takes over, "own 10"
 */
export type Lands = string | null;
export type Total = number;

export interface MethodReport {
  built_at: BuiltAt;
  coverage: Coverage;
  audit: Audit;
  predictability: Predictability;
  decisions: Decisions | null;
}
export interface SeasonCoverage {
  season: Season;
  games: Games;
  plays: Plays;
  ftn_charted: FtnCharted;
  participation: Participation;
}
export interface AuditCheck {
  name: Name;
  title: Title;
  severity: Severity;
  status: Status;
  summary: Summary;
  why: Why;
}
export interface Predictability {
  snaps: Snaps;
  seasons: Seasons;
  pass_rate: PassRate;
  k: K;
  models: Models;
  by_season: BySeason;
  calibration: Calibration;
  false_tells: FalseTells | null;
}
export interface ModelScore {
  name: Name1;
  log_loss: LogLoss;
  brier: Brier;
  accuracy: Accuracy;
}
export interface SeasonScore {
  season: Season1;
  baseline_accuracy: BaselineAccuracy;
  league_accuracy: LeagueAccuracy;
  league_log_loss: LeagueLogLoss;
}
export interface CalibrationBin {
  predicted: Predicted;
  observed: Observed;
  n: N;
}
export interface FalseTells {
  sims: Sims;
  uncorrected: Uncorrected;
  corrected: Corrected;
}
export interface Decisions {
  plays: Plays1;
  log_loss: LogLoss1;
  log_loss_nflverse: LogLossNflverse;
  calibration: Calibration1;
  fg_make: FgMake;
  fourth_and_convert: FourthAndConvert;
  decisions: Decisions1;
  verdicts: Verdicts;
  league_go_rate_when_go: LeagueGoRateWhenGo;
  close_call: CloseCall;
  handover_seconds: HandoverSeconds;
  example?: WorkedCall | null;
}
export interface FgMake {
  [k: string]: number;
}
export interface FourthAndConvert {
  [k: string]: number;
}
export interface Verdicts {
  [k: string]: number;
}
/**
 * The season's costliest 4th down, with every number behind its grade.
 */
export interface WorkedCall {
  week: Week;
  opponent: Opponent;
  qtr: Qtr;
  clock: Clock;
  margin: Margin;
  ydstogo: Ydstogo;
  field: Field;
  kick_yards: KickYards;
  choice: Choice;
  best: Best;
  cost: Cost;
  description: Description;
  go: Branch;
  fg: Branch | null;
  punt: Branch | null;
}
/**
 * One option of a worked 4th down: its odds and what each outcome leaves.
 */
export interface Branch {
  chance: Chance;
  win_if_yes: WinIfYes;
  win_if_no: WinIfNo;
  lands?: Lands;
  total: Total;
}
