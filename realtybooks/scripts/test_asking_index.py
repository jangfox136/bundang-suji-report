import unittest
from collect_asking_index import retain_history


class RetainHistoryTests(unittest.TestCase):
 def test_rotating_window_preserves_old_weeks_and_accepts_corrections(self):
  def week(date, rate):return {'weekStart':date,'priceBands':{'10':{'count':3,'rate':rate}}}
  old={'regions':[{'lawd':'41135','priceBandVersion':5,'asOf':'2026.12.02','weekly':[week('2026-11-16',-.2),week('2026-11-23',-.3)]}]}
  new={'regions':[{'lawd':'41135','priceBandVersion':5,'asOf':'2026.12.09','weekly':[week('2026-11-23',-.4),week('2026-11-30',.1)]}]}
  merged=retain_history(old,new)['regions'][0]
  self.assertEqual([w['weekStart'] for w in merged['weekly']],['2026-11-16','2026-11-23','2026-11-30'])
  self.assertEqual(merged['weekly'][1]['priceBands']['10']['rate'],-.4)
  self.assertEqual(merged['asOf'],'2026.12.09')

 def test_methodology_change_requires_review(self):
  old={'regions':[{'lawd':'41135','priceBandVersion':5,'weekly':[]}]}
  new={'regions':[{'lawd':'41135','priceBandVersion':6,'weekly':[]}]}
  with self.assertRaises(AssertionError):retain_history(old,new)


if __name__=='__main__':unittest.main()
