CREATE TABLE IF NOT EXISTS goods_allocation_inputs(
 allocation_id TEXT PRIMARY KEY REFERENCES goods_delivery_allocations(id),
 input_quantity TEXT NOT NULL,input_unit TEXT NOT NULL,
 numerator INTEGER NOT NULL CHECK(numerator>0 AND typeof(numerator)='integer'),
 denominator INTEGER NOT NULL CHECK(denominator>0 AND typeof(denominator)='integer')
);
CREATE TRIGGER IF NOT EXISTS goods_input_no_update BEFORE UPDATE ON goods_allocation_inputs BEGIN SELECT RAISE(ABORT,'Goods input immutable'); END;
CREATE TRIGGER IF NOT EXISTS goods_input_no_delete BEFORE DELETE ON goods_allocation_inputs BEGIN SELECT RAISE(ABORT,'Goods input immutable'); END;
