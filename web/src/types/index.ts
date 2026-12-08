/* Generated from the Pydantic DataIndex model by npm run gen:types. Do not edit. */

export type Team = string;
export type Pages = string[];
export type CurrentSeason = number;
export type Seasons = number[];
export type BuiltAt = string;
export type DataThrough = string;
export type Team1 = string;
export type Week = number;
export type Gameday = string;
export type JaxHome = boolean;
export type Team2 = string;
export type Name = string;
export type Opponents = TeamRef[];

export interface DataIndex {
  team: Team;
  pages: Pages;
  current_season: CurrentSeason;
  seasons: Seasons;
  built_at: BuiltAt;
  data_through: DataThrough;
  next_opponent: NextGame | null;
  opponents: Opponents;
}
export interface NextGame {
  team: Team1;
  week: Week;
  gameday: Gameday;
  jax_home: JaxHome;
}
export interface TeamRef {
  team: Team2;
  name: Name;
}
