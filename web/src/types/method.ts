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
