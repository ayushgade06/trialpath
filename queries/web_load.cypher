// Templates the web worker uses to replay graph.json.gz into an in-memory Relate WASM store, 5k rows per batch.
// {Label}/{Type}/{key} placeholders are filled from the payload header; values are never interpolated.
// @nodes
UNWIND $rows AS r CREATE (n:{Label}) SET n = r
// @rels
UNWIND $rows AS r MATCH (a:{Start} {{skey}: r.s}) MATCH (b:{End} {{ekey}: r.e}) CREATE (a)-[x:{Type}]->(b) SET x = r.p
