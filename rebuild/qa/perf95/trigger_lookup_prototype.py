"""QA-only: retain every catalogue hash; share repeated trigger function lookup."""
import hashlib
from metadata_batch_prototype import TEMPLATE_SHA, normalized
LOOKUP="(SELECT ns.nspname||'.'||p.proname||'('||oidvectortypes(p.proargtypes)||')' FROM pg_proc p JOIN pg_namespace ns ON ns.oid=p.pronamespace WHERE p.oid=t.tgfoid)"
JOIN='LEFT JOIN pg_constraint c ON c.oid=t.tgconstraint'
CTE="""trigger_functions95 AS MATERIALIZED(
SELECT p.oid,ns.nspname||'.'||p.proname||'('||oidvectortypes(p.proargtypes)||')' AS qualified_name
FROM pg_proc p JOIN pg_namespace ns ON ns.oid=p.pronamespace
WHERE p.oid IN(SELECT t.tgfoid FROM pg_trigger t
WHERE t.tgrelid IN(SELECT oid FROM rels) OR t.tgconstraint IN(SELECT oid FROM fks))),
 """
def rewrite(query):
    if not query.startswith('WITH rels AS'):
        return query
    assert hashlib.sha256(normalized(query).encode()).hexdigest()==TEMPLATE_SHA
    assert query.count(LOOKUP)==query.count(JOIN)==query.count('metadata AS(SELECT')==1
    return query.replace('metadata AS(SELECT',CTE+'metadata AS(SELECT',1).replace(LOOKUP,'tf95.qualified_name',1).replace(JOIN,JOIN+' LEFT JOIN trigger_functions95 tf95 ON tf95.oid=t.tgfoid',1)
