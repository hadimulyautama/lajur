//! Existing public62 only. No private RPC grant, raw SELECT or second writer.
//! The final successor seal remains deliberately unallocated until combined QA.
pub const REGISTRY_SHA:Option<&str>=None;
pub const PRESENT_SQL:&str="SELECT false";
pub const REGISTRY_SQL:&str="SELECT NULL::text";
pub const READ_SQL:&str="SELECT lajur.snapshot_perolehan_aset62(($2::jsonb->>'acquisition_id')::uuid,NULL::uuid,$1::text,coalesce($2::jsonb->'input','{}'::jsonb),NULL::uuid)";
// Command targets the asset identity returned by the canonical read. The writer
// checks tenant, locked financial fingerprint and global nonce. Do not invoke
// the RR/RO book reader inside this READ COMMITTED write transaction.
pub const APPLY_SQL:&str=r#"SELECT jsonb_build_object('company_id',$1::jsonb->'company_id','asset_id',$1::jsonb->'asset_id','request_id',$1::jsonb->'request_id','receipt_id',lajur.simpan_aset_register62(($1::jsonb->>'asset_id')::uuid,0,($1::jsonb->>'request_id')::uuid,'penyesuaian',jsonb_build_object('input',$1::jsonb->'input','fingerprint',$1::jsonb->'fingerprint')))"#;
