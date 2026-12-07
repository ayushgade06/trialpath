// Constraints and indexes for the TrialPath store (applied after `relate import`).
CREATE CONSTRAINT trial_id IF NOT EXISTS FOR (t:Trial) REQUIRE t.nct_id IS UNIQUE;
CREATE CONSTRAINT crit_id IF NOT EXISTS FOR (c:Criterion) REQUIRE c.id IS UNIQUE;
CREATE CONSTRAINT cond_id IF NOT EXISTS FOR (c:Condition) REQUIRE c.cid IS UNIQUE;
CREATE CONSTRAINT drug_id IF NOT EXISTS FOR (d:Drug) REQUIRE d.name IS UNIQUE;
CREATE CONSTRAINT class_id IF NOT EXISTS FOR (k:DrugClass) REQUIRE k.name IS UNIQUE;
CREATE CONSTRAINT fac_id IF NOT EXISTS FOR (f:Facility) REQUIRE f.key IS UNIQUE;
CREATE CONSTRAINT bio_id IF NOT EXISTS FOR (b:Biomarker) REQUIRE b.name IS UNIQUE;
CREATE CONSTRAINT concept_id IF NOT EXISTS FOR (x:Concept) REQUIRE x.name IS UNIQUE;
CREATE INDEX trial_status IF NOT EXISTS FOR (t:Trial) ON (t.status);
CREATE POINT INDEX fac_loc IF NOT EXISTS FOR (f:Facility) ON (f.location);
CREATE FULLTEXT INDEX trial_text IF NOT EXISTS FOR (t:Trial) ON EACH [t.title, t.official_title, t.conditions_text];
CREATE FULLTEXT INDEX crit_text IF NOT EXISTS FOR (c:Criterion) ON EACH [c.text];
