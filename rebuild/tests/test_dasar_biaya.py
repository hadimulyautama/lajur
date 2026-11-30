import unittest
from dataclasses import replace
from cost_oracle29 import Source,Invalid,allocate,consume,group_inputs,distribute,conversion

def source(ident,q,v,warehouse='A',product='beras',day='2026-01-01',ordinal=1):
    return Source(ident,warehouse,product,q,v,day,ordinal,ident)

class CostBasisTests(unittest.TestCase):
    def test_remaining_halfup_lastcarry_zero(self):
        q,v=6,1
        for take,expected in ((1,0),(2,0),(3,1)):
            amount=allocate(q,v,take);self.assertEqual(amount,expected);q-=take;v-=amount
        self.assertEqual((q,v),(0,0));self.assertEqual(allocate(20,0,7),0);self.assertEqual(allocate(6,1,3),1)
    def test_fifo_oracle_origin_age(self):
        sources=(source('older',10,10000),source('newer',10,14000,ordinal=2))
        uses,left=consume(sources,12,'FIFO')
        self.assertEqual(sum(x.value for x in uses),12800);self.assertEqual([(s.quantity,s.value) for s in left],[(8,11200)])
        fragments=tuple(replace(s,warehouse='B',id='t-'+s.id,quantity=u.quantity,value=u.value) for s,u in zip(sources,uses))
        uses,left=consume((source('existing',2,4000,'B',day='2026-02-01'),*fragments),5,'FIFO')
        self.assertEqual(sum(x.value for x in uses),5000);self.assertEqual(sum(x.value for x in left),11800)
    def test_average_pool_oracle(self):
        uses,left=consume((source('pool',20,24000),),12,'AVERAGE')
        self.assertEqual((uses[0].value,left[0].quantity,left[0].value),(14400,8,9600))
        with self.assertRaises(Invalid):consume((source('a',10,10000),source('b',10,14000)),12,'AVERAGE')
    def test_no_default_crosswarehouse_duplicate(self):
        for method in ('','FIFO_COMPANY','fifo',None):
            with self.assertRaises(Invalid):consume((source('a',10,100),),1,method)
        with self.assertRaises(Invalid):consume((source('a',10,100),source('b',10,200,'B')),1,'FIFO')
        with self.assertRaises(Invalid):consume((source('a',10,100),source('a',10,100)),1,'FIFO')
    def test_duplicate_rows_before_rounding(self):
        rows=(('A','beras',1),('A','beras',2),('A','beras',0))
        self.assertEqual(group_inputs(rows),(('A','beras',3),))
        p=conversion((source('a',6,1),),rows,('A','hasil',1),(),'FIFO')
        s=conversion((source('a',6,1),),(('A','beras',3),),('A','hasil',1),(),'FIFO')
        self.assertEqual(p,s);self.assertEqual(p['output'][3],1)
    def test_self_gross_before_output(self):
        before=source('a',4,400)
        with self.assertRaises(Invalid):conversion((before,),(('A','beras',5),),('A','beras',10),(),'FIFO')
        self.assertEqual((before.quantity,before.value),(4,400))
        p=conversion((before,),(('A','beras',3),),('A','beras',10),(20,),'FIFO')
        self.assertEqual(p['output'],('A','beras',10,320));self.assertEqual([(x.quantity,x.value) for x in p['remaining']],[(1,100)])
    def test_conversion_oracles(self):
        for method,q,v,used,out in (('FIFO',10,10000,5000,6000),('AVERAGE',12,14400,6000,7000)):
            p=conversion((source('basis',q,v,'B'),),(('B','beras',5),),('B','hasil',4),(1000,),method)
            self.assertEqual(sum(x.value for x in p['uses']),used);self.assertEqual(p['output'][3],out)
            self.assertEqual(sum(s.value for s in p['remaining'])+out,v+1000)
    def test_integer_limits(self):
        for bad in (True,1.0,-1):
            with self.assertRaises(Invalid):allocate(bad,1,1)
        with self.assertRaises(Invalid):allocate(0,1,1)
        with self.assertRaises(Invalid):allocate(1,1,2)
        with self.assertRaises(Invalid):distribute(1,(0,))
        self.assertEqual(allocate(10**15,10**14,10**15-1),10**14)
    def test_drilldown_conservation(self):
        for n in range(1,80):
            for value in range(20):self.assertEqual(sum(distribute(value,(0,n,2*n,3*n,0))),value)
        self.assertEqual(distribute(0,(0,0)),(0,0))
    def test_aggregate_pool_may_exceed_document_cap(self):
        q=2*10**15;v=2*10**14
        pool=source('pool',q,v)
        uses,left=consume((pool,),10**15,'AVERAGE')
        self.assertEqual((uses[0].value,left[0].value),(10**14,10**14))
    def test_no_universal_massbalance(self):
        p=conversion((source('wood',20,200,product='kayu'),source('paint',8,80,product='cat')),
          (('A','cat',2),('A','kayu',5)),('A','meja',1),(30,),'FIFO')
        self.assertEqual(p['output'],('A','meja',1,100))
if __name__=='__main__':unittest.main()
