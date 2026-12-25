import {expect,it,vi} from 'vitest';
import {openSources} from './openSources';
import type {Schema} from './api';
const all=Array.from({length:70},(_,i)=>({document_id:'r'+i,can_create:i%7===0}) as Schema['PurchaseSourceSummary']);
const read=vi.fn(async(page:number,size:number)=>({items:all.slice((page-1)*size,page*size),pagination:{page,per_page:20 as const,more:page*size<all.length,total:all.length}}));
it('stops reading once a page is full and continues from there',async()=>{
 const open=openSources();
 const first=await open('',1,5,read);expect(first.items.map(v=>v.document_id)).toEqual(['r0','r7','r14','r21','r28']);expect(first.pagination).toMatchObject({more:true,total:null});expect(read).toHaveBeenCalledTimes(2);
 const second=await open('',2,5,read);expect(second.items.map(v=>v.document_id)).toEqual(['r35','r42','r49','r56','r63']);expect(second.pagination).toMatchObject({more:false,total:10});expect(read).toHaveBeenCalledTimes(4);
});
it('starts over for another search and keeps its place after a failed read',async()=>{
 const open=openSources();await open('a',1,5,read);read.mockClear();
 read.mockRejectedValueOnce(new Error('putus'));await expect(open('a',2,5,read)).rejects.toThrow('putus');
 expect((await open('a',2,5,read)).items).toHaveLength(5);read.mockClear();
 expect((await open('b',1,5,read)).items[0].document_id).toBe('r0');expect(read.mock.calls[0]).toEqual([1,20]);
});
it('leaves out sources another flow owns',async()=>{
 const open=openSources(source=>source.document_id!=='r0');
 expect((await open('',1,2,read)).items.map(v=>v.document_id)).toEqual(['r7','r14']);
});
it('lists the finished ones separately, never mixed with open sources',async()=>{
 expect((await openSources(()=>true,true)('',1,3,read)).items.map(v=>v.document_id)).toEqual(['r1','r2','r3']);
});
