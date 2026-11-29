/* Generated from the Pydantic OpponentReport model by npm run gen:types. Do not edit. */

export type Team = string;
export type Name = string;
export type Season = number;
export type BuiltAt = string;
export type DataThrough = string;
export type Week = number;
export type Gameday = string;
export type JaxHome = boolean;
export type Coach = string | null;
export type CoachLastSeason = string | null;
export type CoachChanged = boolean;
export type Snaps = number;
export type TeamsInLeague = number;
export type Key = string;
export type Label = string;
export type Value = number | null;
export type League = number | null;
export type Rank = number | null;
/**
 * "low": lower is better for the defense; "neutral": style, no better
 */
export type Good = string;
export type Tiles = Tile[];
export type Label1 = string;
export type Snaps1 = number;
export type Dropbacks = number;
export type BlitzRate = number | null;
export type LeagueBlitzRate = number | null;
export type Box = number | null;
export type LeagueBox = number | null;
export type LightBoxRate = number | null;
export type LeagueLightBoxRate = number | null;
export type EpaPass = number | null;
export type LeagueEpaPass = number | null;
export type EpaRush = number | null;
export type LeagueEpaRush = number | null;
/**
 * How often the Jaguars ran this look
 */
export type JaxSnaps = number | null;
export type JaxTell = boolean;
export type ByDown = Split[];
export type VsJaguarsLooks = Split[];
export type Week1 = number;
export type Gameday1 = string;
export type JaxScore = number;
export type OppScore = number;
export type JaxPlays = number;
export type JaxPassRate = number;
export type JaxEpaPlay = number | null;
export type BlitzRate1 = number | null;
export type LightBoxRate1 = number | null;
export type Meetings = Meeting[];
export type Season1 = number;
export type Coach1 = string | null;
export type Dropbacks1 = number;
export type ManRate = number;
export type LeagueManRate = number;
export type Shell1 = string;
export type Share = number;
export type LeagueShare = number;
export type Shells = Shell[];

export interface OpponentReport {
  team: Team;
  name: Name;
  season: Season;
  built_at: BuiltAt;
  data_through: DataThrough;
  /**
   * The next Jaguars game against this team, if scheduled
   */
  game: Game | null;
  coach: Coach;
  coach_last_season: CoachLastSeason;
  coach_changed: CoachChanged;
  snaps: Snaps;
  teams_in_league: TeamsInLeague;
  tiles: Tiles;
  by_down: ByDown;
  vs_jaguars_looks: VsJaguarsLooks;
  meetings: Meetings;
  coverage: Coverage | null;
}
export interface Game {
  week: Week;
  gameday: Gameday;
  jax_home: JaxHome;
}
export interface Tile {
  key: Key;
  label: Label;
  value: Value;
  league: League;
  rank: Rank;
  good: Good;
}
/**
 * One slice (a down group or a look): the opponent's defense against the league's.
 */
export interface Split {
  label: Label1;
  snaps: Snaps1;
  dropbacks: Dropbacks;
  blitz_rate: BlitzRate;
  league_blitz_rate: LeagueBlitzRate;
  box: Box;
  league_box: LeagueBox;
  light_box_rate: LightBoxRate;
  league_light_box_rate: LeagueLightBoxRate;
  epa_pass: EpaPass;
  league_epa_pass: LeagueEpaPass;
  epa_rush: EpaRush;
  league_epa_rush: LeagueEpaRush;
  jax_snaps?: JaxSnaps;
  jax_tell?: JaxTell;
}
export interface Meeting {
  week: Week1;
  gameday: Gameday1;
  jax_score: JaxScore;
  opp_score: OppScore;
  jax_plays: JaxPlays;
  jax_pass_rate: JaxPassRate;
  jax_epa_play: JaxEpaPlay;
  blitz_rate: BlitzRate1;
  light_box_rate: LightBoxRate1;
}
export interface Coverage {
  season: Season1;
  coach: Coach1;
  dropbacks: Dropbacks1;
  man_rate: ManRate;
  league_man_rate: LeagueManRate;
  shells: Shells;
}
export interface Shell {
  shell: Shell1;
  share: Share;
  league_share: LeagueShare;
}
