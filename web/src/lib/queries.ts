// The one Cypher library shared with the Python CLI and MCP server (repo-root queries/*.cypher).
import candidates from "../../../queries/candidates.cypher?raw";
import evalPrior from "../../../queries/eval_prior_therapy.cypher?raw";
import evalRules from "../../../queries/eval_rules.cypher?raw";
import decisive from "../../../queries/decisive_questions.cypher?raw";
import upsert from "../../../queries/patient_upsert.cypher?raw";
import del from "../../../queries/patient_delete.cypher?raw";
import detail from "../../../queries/trial_detail.cypher?raw";
import sites from "../../../queries/trial_sites.cypher?raw";
import search from "../../../queries/search_trials.cypher?raw";
import schema from "../../../queries/schema.cypher?raw";
import enrich from "../../../queries/enrich.cypher?raw";
import webLoad from "../../../queries/web_load.cypher?raw";
import profilesSave from "../../../queries/profiles_save.cypher?raw";
import profilesList from "../../../queries/profiles_list.cypher?raw";
import profilesDelete from "../../../queries/profiles_delete.cypher?raw";

export const QUERIES = {
  candidates, eval_prior_therapy: evalPrior, eval_rules: evalRules, decisive_questions: decisive,
  patient_upsert: upsert, patient_delete: del, trial_detail: detail, trial_sites: sites, search_trials: search,
  profiles_save: profilesSave, profiles_list: profilesList, profiles_delete: profilesDelete,
} as const;
export type QueryName = keyof typeof QUERIES;

/** Split a multi-statement .cypher file into statements (drops // comments). */
export const statements = (src: string) =>
  src.split("\n").filter((l) => !l.trim().startsWith("//")).join("\n").split(";").map((s) => s.trim()).filter(Boolean);

export const SCHEMA = statements(schema);
export const ENRICH = statements(enrich);
const section = (tag: string) => webLoad.split(`// @${tag}\n`)[1].split("\n")[0].trim();
export const LOAD_NODES = section("nodes");
export const LOAD_RELS = section("rels");
