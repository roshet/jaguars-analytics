/* Generated from the Pydantic DataIndex model by npm run gen:types. Do not edit. */

export type Team = string;
export type CurrentSeason = number;
export type Seasons = number[];
export type BuiltAt = string;
export type DataThrough = string;

export interface DataIndex {
  team: Team;
  current_season: CurrentSeason;
  seasons: Seasons;
  built_at: BuiltAt;
  data_through: DataThrough;
}
