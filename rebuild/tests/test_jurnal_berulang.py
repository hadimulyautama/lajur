"""Deterministic calendar acceptance, never starts a worker or clock."""
import sys,unittest
from pathlib import Path
from datetime import date
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app.jurnal_berulang import Schedule,Invalid,form_schedule
class MonthlyCalendar(unittest.TestCase):
 def test_anchor31_does_not_drift_after_short_month(self):
  s=Schedule(date(2026,1,31),1,None)
  self.assertEqual([s.occurrence(i) for i in range(1,5)],[date(2026,1,31),date(2026,2,28),date(2026,3,31),date(2026,4,30)])
 def test_leap_february_and_yearly_interval_keep_original_anchor(self):
  s=Schedule(date(2024,2,29),12,None)
  self.assertEqual([s.occurrence(i) for i in range(1,6)],[date(2024,2,29),date(2025,2,28),date(2026,2,28),date(2027,2,28),date(2028,2,29)])
 def test_end_is_inclusive_and_then_no_next_run(self):
  s=Schedule(date(2026,1,31),1,date(2026,3,31))
  self.assertEqual(s.next_date(2),date(2026,3,31));self.assertIsNone(s.next_date(3));self.assertFalse(s.due(date(2026,12,4),3))
 def test_end_between_occurrences_excludes_later_date(self):
  s=Schedule(date(2026,1,31),1,date(2026,3,30));self.assertEqual(s.occurrence(2),date(2026,2,28));self.assertIsNone(s.occurrence(3))
 def test_due_today_future_and_stopped_are_distinct(self):
  s=Schedule(date(2026,12,4),1,None)
  self.assertTrue(s.due(date(2026,12,4),0));self.assertFalse(s.due(date(2026,12,4),1));self.assertIsNone(s.next_date(0,stopped=True))
 def test_maximum_date_stops_without_overflow(self):
  s=Schedule(date(9999,12,31),1,None);self.assertEqual(s.occurrence(1),date(9999,12,31));self.assertIsNone(s.occurrence(2));self.assertIsNone(s.occurrence(10**50))
 def test_new_start_cannot_backdate_but_existing_calendar_stays_readable(self):
  s=Schedule(date(2026,1,1),1,None);self.assertEqual(s.occurrence(2),date(2026,2,1));self.assertRaises(Invalid,s.require_new_start,date(2026,12,4))
  self.assertEqual(Schedule(date(2026,12,4),1,None).require_new_start(date(2026,12,4)).start,date(2026,12,4))
 def test_bad_interval_ordinal_and_types_rejected(self):
  for interval in [0,13,True,1.0,'1']:self.assertRaises(Invalid,Schedule,date(2026,1,1),interval,None)
  s=Schedule(date(2026,1,1),1,None)
  for ordinal in [0,-1,True,1.2,'1']:self.assertRaises(Invalid,s.occurrence,ordinal)
  self.assertRaises(Invalid,s.next_date,-1);self.assertRaises(Invalid,Schedule,date(2026,1,1),1,date(2025,12,31))
 def test_form_requires_explicit_end_choice(self):
  p=dict(mulai='04-12-2026',interval_bulan='1',selesai='',tanpa_akhir='')
  self.assertRaises(Invalid,form_schedule,p);p['tanpa_akhir']='1';self.assertIsNone(form_schedule(p).end)
  p['selesai']='04-01-2027';self.assertIsNone(form_schedule(p).end)
  p['tanpa_akhir']='';self.assertEqual(form_schedule(p).end,date(2027,1,4))
 def test_payload_is_stable_iso_and_integer(self):
  self.assertEqual(form_schedule(dict(mulai='31-01-2026',interval_bulan='2',selesai='31-05-2026',tanpa_akhir='')).payload(),dict(mulai='2026-01-31',interval_bulan=2,selesai='2026-05-31'))
if __name__=='__main__':unittest.main()
