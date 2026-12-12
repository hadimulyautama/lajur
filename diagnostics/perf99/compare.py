"""Private runner adapter for Beta99 vs its four-file metadata-read candidate.

The runtime product patch is applied only to a second disposable source checkout.
The reused profiler is the immutable successful ff801103 helper (sha below).
No database/result cache, role/config change, global JIT switch, or hosted IO.
"""
from pathlib import Path
import argparse,base64,hashlib,importlib.util,json,os,re,subprocess,sys
BASE='4a68bf6886c7cce4097dd91e615b50ed23d32c46'
PROFILER_SHA='02075c5f813f867c34ea95dd27ba1f5747f732c62bd37464aedf9c6d45476843'
PATCH_SHA='e97268474563c67d8b51598381ed605c70501635b2b5bc2732f71a3b3f5ccecb'
PATCH_B64='ZGlmZiAtLWdpdCBhL3JlYnVpbGQvYXBwL21ldGFkYXRhX3JlYWQ5OS5weSBiL3JlYnVpbGQvYXBwL21ldGFkYXRhX3JlYWQ5OS5weQpuZXcgZmlsZSBtb2RlIDEwMDY0NAppbmRleCAwMDAwMDAwMDAwMDAwMDAwMDAwMDAwMDAwMDAwMDAwMDAwMDAwMDAwLi40NzQ3YzRlMzk1NTVhMGZiZjZjNzcyZjY5YzE2MDBmMGZiNjE4NGNhCi0tLSAvZGV2L251bGwKKysrIGIvcmVidWlsZC9hcHAvbWV0YWRhdGFfcmVhZDk5LnB5CkBAIC0wLDAgKzEsMzkgQEAKKyIiIkJvdW5kZWQgbWV0YWRhdGEtcXVlcnkgcGxhbiBjYW5kaWRhdGU7IG5vIHJlc3VsdCBjYWNoZSBvciBuZXcgU1FMIHByb29mLgorCitPbmx5IHRocmVlIGltbXV0YWJsZSBjYXRhbG9ndWUgc3RhdGVtZW50cyBtZWFzdXJlZCBpbiBydW40ODkzMzgwMzMzMCBxdWFsaWZ5LgorQWxsIG9yaWdpbmFsIHByZWRpY2F0ZXMsIGZpZWxkcywgb3JkZXJpbmcgYW5kIGV4cGVjdGVkIGZpbmdlcnByaW50cyByZW1haW4gb3duZWQKK2J5IHRoZWlyIHNvdXJjZSBtb2R1bGVzLiBVbmtub3duL2NoYW5nZWQgc3RhdGVtZW50cyBydW4gdmVyYmF0aW0uCisiIiIKK2ltcG9ydCBoYXNobGliCisKK1BJTlM9ZnJvemVuc2V0KHsKKyAgICAnMTVlNDllNGQ3ZGJhYjQ0Zjk4ZGRjMjg2NTM0YzJjMDBhNTkwY2RiNjNhNzg4MjUwYjExNzYzNDYwNGYyNWJkYycsCisgICAgJzk5ZjA3MWNkNGI3NTE3OTIxNjA2ZmIwY2MwMDg2YjMwODFlODVkOGM0MzMzMGI5MTczMWY4YTdjYmUzMDY1ODYnLAorICAgICdkMWI1OGMxYTA3YTVlNTNmNTk3ODFiNTNiZmRlMjY4MjI1MWFiYzlhMzVmMzQzODYxYmEwMDUzYTExMDY1ZDdlJywKK30pCitfTE9PS1VQPSIoU0VMRUNUIG5zLm5zcG5hbWV8fCcuJ3x8cC5wcm9uYW1lfHwnKCd8fG9pZHZlY3RvcnR5cGVzKHAucHJvYXJndHlwZXMpfHwnKScgRlJPTSBwZ19wcm9jIHAgSk9JTiBwZ19uYW1lc3BhY2UgbnMgT04gbnMub2lkPXAucHJvbmFtZXNwYWNlIFdIRVJFIHAub2lkPXQudGdmb2lkKSIKK19KT0lOPSdMRUZUIEpPSU4gcGdfY29uc3RyYWludCBjIE9OIGMub2lkPXQudGdjb25zdHJhaW50JworX01BUktFUj0nbWV0YWRhdGEgQVMoU0VMRUNUJworX0NURT0iIiJtZXRhZGF0YV90cmlnZ2VyX2Z1bmN0aW9uczk5IEFTIE1BVEVSSUFMSVpFRCgKK1NFTEVDVCBwLm9pZCxucy5uc3BuYW1lfHwnLid8fHAucHJvbmFtZXx8JygnfHxvaWR2ZWN0b3J0eXBlcyhwLnByb2FyZ3R5cGVzKXx8JyknIEFTIHF1YWxpZmllZF9uYW1lCitGUk9NIHBnX3Byb2MgcCBKT0lOIHBnX25hbWVzcGFjZSBucyBPTiBucy5vaWQ9cC5wcm9uYW1lc3BhY2UKK1dIRVJFIHAub2lkIElOKFNFTEVDVCB0LnRnZm9pZCBGUk9NIHBnX3RyaWdnZXIgdAorV0hFUkUgdC50Z3JlbGlkIElOKFNFTEVDVCBvaWQgRlJPTSByZWxzKSBPUiB0LnRnY29uc3RyYWludCBJTihTRUxFQ1Qgb2lkIEZST00gZmtzKSkpLAorICIiIgorCitkZWYgY2F0YWxvZ3VlX3NxbChxdWVyeSk6CisgICAgIiIiU2hhcmUgb25seSB0aGUgdHJpZ2dlci1mdW5jdGlvbiBsb29rdXAgaW5zaWRlIG9uZSBleGFjdCBTUUwgc3RhdGVtZW50LgorCisgICAgcGdfcHJvYy5vaWQgaXMgdW5pcXVlLiBMRUZUIEpPSU4gcHJlc2VydmVzIE5VTEwgd2hlbiBhIGZ1bmN0aW9uIGlzIGFic2VudCwKKyAgICBhcyBkaWQgdGhlIG9yaWdpbmFsIHNjYWxhciBzdWJxdWVyeS4gVGhlIG1hdGVyaWFsaXplZCBzZXQgY29udGFpbnMgb25seQorICAgIHRyaWdnZXIgZnVuY3Rpb25zIGFscmVhZHkgcmVmZXJlbmNlZCBieSB0aGUgb3JpZ2luYWwgcmVscy9ma3MgcHJlZGljYXRlcy4KKyAgICBJdCBiZWxvbmdzIHRvIHRoaXMgc3RhdGVtZW50LCBpbnZva2VyIHJvbGUgYW5kIHNuYXBzaG90OyBubyBjcm9zcy1yZXF1ZXN0CisgICAgbWV0YWRhdGEvcmVzdWx0cywgZGF0YWJhc2Ugc2V0dGluZ3Mgb3IgcGVybWlzc2lvbiBjaGFuZ2VzIGFyZSBpbnRyb2R1Y2VkLgorICAgICIiIgorICAgIGlmIG5vdCBpc2luc3RhbmNlKHF1ZXJ5LHN0cikgb3IgaGFzaGxpYi5zaGEyNTYocXVlcnkuZW5jb2RlKCkpLmhleGRpZ2VzdCgpIG5vdCBpbiBQSU5TOgorICAgICAgICByZXR1cm4gcXVlcnkKKyAgICBpZiBub3QgcXVlcnkuc3RhcnRzd2l0aCgnV0lUSCByZWxzIEFTJykgb3IgYW55KHF1ZXJ5LmNvdW50KHgpIT0xIGZvciB4IGluIChfTE9PS1VQLF9KT0lOLF9NQVJLRVIpKToKKyAgICAgICAgcmFpc2UgVmFsdWVFcnJvcignUGlubmVkIG1ldGFkYXRhIHF1ZXJ5IHNoYXBlIGNvdWxkIG5vdCBiZSB2ZXJpZmllZC4nKQorICAgIHJldHVybiAocXVlcnkucmVwbGFjZShfTUFSS0VSLF9DVEUrX01BUktFUiwxKQorICAgICAgICAgICAgICAgICAucmVwbGFjZShfTE9PS1VQLCd0Zjk5LnF1YWxpZmllZF9uYW1lJywxKQorICAgICAgICAgICAgICAgICAucmVwbGFjZShfSk9JTixfSk9JTisnIExFRlQgSk9JTiBtZXRhZGF0YV90cmlnZ2VyX2Z1bmN0aW9uczk5IHRmOTkgT04gdGY5OS5vaWQ9dC50Z2ZvaWQnLDEpKQpkaWZmIC0tZ2l0IGEvcmVidWlsZC9hcHAvcmVhZF9zbmFwc2hvdDk1LnB5IGIvcmVidWlsZC9hcHAvcmVhZF9zbmFwc2hvdDk1LnB5CmluZGV4IDEzYmQyYmVkMzVkMmNmM2FmN2MwZDI5NGIxOTAzY2IzNTkzM2E3NTkuLjk3MzFlNzRlYjRhZDNjNmI2MzEyMWY5YmZkNWE5MGQzN2UxMmVmOTIgMTAwNjQ0Ci0tLSBhL3JlYnVpbGQvYXBwL3JlYWRfc25hcHNob3Q5NS5weQorKysgYi9yZWJ1aWxkL2FwcC9yZWFkX3NuYXBzaG90OTUucHkKQEAgLTUsNyArNSw4IEBAIHJldXNlLiBVbmxpc3RlZCByZWFkcyBwYXNzIHRocm91Z2g7IHRyYW5zYWN0aW9uL3Nlc3Npb24vY3Vyc29yIGVzY2FwZSBkaXNhYmxlcyByCiAiIiIKIGltcG9ydCByZQogZnJvbSBwc3ljb3BnLnBxIGltcG9ydCBUcmFuc2FjdGlvblN0YXR1cwotZnJvbSAuaGVhbHRoX2NhdGFsb2d1ZSBpbXBvcnQgSGVhbHRoQ2F0YWxvZ3VlCitmcm9tIC5oZWFsdGhfY2F0YWxvZ3VlIGltcG9ydCBIZWFsdGhDYXRhbG9ndWUsX1JvdworZnJvbSAubWV0YWRhdGFfcmVhZDk5IGltcG9ydCBjYXRhbG9ndWVfc3FsCiBmcm9tIC4gaW1wb3J0IGZpbmFuY2lhbF9zdGFydHVwNzQsYXNldF9nYXRlNjIKIAogCkBAIC01OCw3ICs1OSwxNyBAQCBjbGFzcyBSZWFkU25hcHNob3QoSGVhbHRoQ2F0YWxvZ3VlKToKICAgICAgICAgICAgIGV4Y2VwdCBCYXNlRXhjZXB0aW9uOgogICAgICAgICAgICAgICAgIHNlbGYuX2ludmFsaWRhdGUocGVybWFuZW50PVRydWUpCiAgICAgICAgICAgICAgICAgcmFpc2UKLSAgICAgICAgcmV0dXJuIHN1cGVyKCkuZXhlY3V0ZShxdWVyeSxwYXJhbXMsKiprd2FyZ3MpCisgICAgICAgICMgQ2FjaGUgaWRlbnRpdHkgc3RheXMgdGhlIG9yaWdpbmFsIHBpbm5lZCBTUUwgYW5kIHBhcmFtZXRlcnMuCisgICAgICAgICMgT25seSBhbiBlbGlnaWJsZSBtaXNzIGNhbiB1c2UgdGhlIGJvdW5kZWQgZXF1aXZhbGVudCBxdWVyeSBwbGFuLgorICAgICAgICBpZiBrZXkgbm90IGluIHNlbGYucm93czoKKyAgICAgICAgICAgIHRyeToKKyAgICAgICAgICAgICAgICByb3c9c2VsZi5jb25uZWN0aW9uLmV4ZWN1dGUoY2F0YWxvZ3VlX3NxbChxdWVyeSkscGFyYW1zKS5mZXRjaG9uZSgpCisgICAgICAgICAgICBleGNlcHQgQmFzZUV4Y2VwdGlvbjoKKyAgICAgICAgICAgICAgICBzZWxmLl9pbnZhbGlkYXRlKHBlcm1hbmVudD1UcnVlKQorICAgICAgICAgICAgICAgIHJhaXNlCisgICAgICAgICAgICBpZiByb3cgaXMgTm9uZTpyZXR1cm4gX1JvdyhOb25lKQorICAgICAgICAgICAgc2VsZi5yb3dzW2tleV09cm93CisgICAgICAgIHJldHVybiBfUm93KHNlbGYucm93c1trZXldKQogCiAgICAgZGVmIGN1cnNvcihzZWxmLCphcmdzLCoqa3dhcmdzKToKICAgICAgICAgc2VsZi5faW52YWxpZGF0ZShwZXJtYW5lbnQ9VHJ1ZSkKZGlmZiAtLWdpdCBhL3JlYnVpbGQvdGVzdHMvdGVzdF9tZXRhZGF0YV9yZWFkOTkucHkgYi9yZWJ1aWxkL3Rlc3RzL3Rlc3RfbWV0YWRhdGFfcmVhZDk5LnB5Cm5ldyBmaWxlIG1vZGUgMTAwNjQ0CmluZGV4IDAwMDAwMDAwMDAwMDAwMDAwMDAwMDAwMDAwMDAwMDAwMDAwMDAwMDAuLmMwNGVjMmY0ZGU4OTQ3NGNkZTBhYjBiN2M0NjM2NGE2NGY0MGRhYzMKLS0tIC9kZXYvbnVsbAorKysgYi9yZWJ1aWxkL3Rlc3RzL3Rlc3RfbWV0YWRhdGFfcmVhZDk5LnB5CkBAIC0wLDAgKzEsOTIgQEAKKyIiIkRlbHRhIG9yYWNsZXMgZm9yIGEgYm91bmRlZCBxdWVyeS1wbGFuIGNoYW5nZTsgbmF0aXZlIFNRTCBwYXJpdHkgaXMgc2VwYXJhdGUuIiIiCitpbXBvcnQgaGFzaGxpYixzeXMsdW5pdHRlc3QKK2Zyb20gcGF0aGxpYiBpbXBvcnQgUGF0aAorZnJvbSB1bml0dGVzdC5tb2NrIGltcG9ydCBwYXRjaAorc3lzLnBhdGhbOjBdPVtzdHIoUGF0aChfX2ZpbGVfXykucmVzb2x2ZSgpLnBhcmVudHNbMV0pLHN0cihQYXRoKF9fZmlsZV9fKS5yZXNvbHZlKCkucGFyZW50KV0KK2Zyb20gYXBwIGltcG9ydCBmaW5hbmNpYWxfc3RhcnR1cDc0IGFzIGYsbG90X3N0YXJ0dXA3MiBhcyBsb3QscGF5bWVudF9jb3JyZWN0aW9uX3N0YXJ0dXA3MyBhcyBwYXltZW50Citmcm9tIGFwcC5tZXRhZGF0YV9yZWFkOTkgaW1wb3J0IGNhdGFsb2d1ZV9zcWwsUElOUworZnJvbSBhcHAucmVhZF9zbmFwc2hvdDk1IGltcG9ydCBSZWFkU25hcHNob3QKK2Zyb20gdGVzdF9yZWFkX3NuYXBzaG90OTUgaW1wb3J0IFJhdworZnJvbSB0ZXN0X2ZpbmFuY2lhbF9zdGFydHVwNzQgaW1wb3J0IEN1cnNvcgorCitIT1Q9KGYuQ0FUQUxPRyxsb3QuQ0FUQUxPRyxwYXltZW50LkNBVEFMT0cpCisKK2NsYXNzIFF1ZXJ5Q29udHJhY3QodW5pdHRlc3QuVGVzdENhc2UpOgorIGRlZiB0ZXN0X29ubHlfdGhyZWVfbWVhc3VyZWRfcXVlcmllc19xdWFsaWZ5KHNlbGYpOgorICBzZWxmLmFzc2VydEVxdWFsKHtoYXNobGliLnNoYTI1NihxLmVuY29kZSgpKS5oZXhkaWdlc3QoKWZvciBxIGluIEhPVH0sUElOUykKKyAgY2hlY2tzPXR1cGxlKGYuY2F0YWxvZ3VlX2NoZWNrcygpKQorICBzZWxmLmFzc2VydEVxdWFsKHN1bShjYXRhbG9ndWVfc3FsKHEpIT1xIGZvciBxLHAsZSBpbiBjaGVja3MpLDMpCisgIGZvciBxIGluIEhPVDoKKyAgIGFjdHVhbD1jYXRhbG9ndWVfc3FsKHEpCisgICBzZWxmLmFzc2VydEluKCdtZXRhZGF0YV90cmlnZ2VyX2Z1bmN0aW9uczk5IEFTIE1BVEVSSUFMSVpFRCcsYWN0dWFsKQorICAgc2VsZi5hc3NlcnROb3RJbignU0VUICcsYWN0dWFsKQorICAgc2VsZi5hc3NlcnROb3RJbignc2V0X2NvbmZpZycsYWN0dWFsKQorICAgc2VsZi5hc3NlcnROb3RJbignU0VDVVJJVFkgREVGSU5FUicsYWN0dWFsKQorICAgc2VsZi5hc3NlcnRFcXVhbChhY3R1YWwuY291bnQoJ3RmOTkucXVhbGlmaWVkX25hbWUnKSwxKQorICAgIyBSZW1haW5pbmcgbWV0YWRhdGEgY2F0ZWdvcmllcyBhbmQgdGhlIGNhbm9uaWNhbCBmaW5hbCBoYXNoIHJlbWFpbiBwcmVzZW50LgorICAgZm9yIG1hcmtlciBpbiAoIidyZWxhdGlvbnMnIiwiJ2NvbHVtbnMnIiwiJ2NvbnN0cmFpbnRzJyIsIidpbmRleGVzJyIsIidwb2xpY2llcyciLCIndHJpZ2dlcnMnIiwiJ2Z1bmN0aW9ucyciLCJzaGEyNTYoY29udmVydF90byhib2R5Ojp0ZXh0LCdVVEY4JykpIik6CisgICAgc2VsZi5hc3NlcnRFcXVhbChxLmNvdW50KG1hcmtlciksYWN0dWFsLmNvdW50KG1hcmtlcikpCisgZGVmIHRlc3RfY2hhbmdlZF91bmtub3duX29yX3VucGFyc2VhYmxlX3NxbF9pc19uZXZlcl9yZXdyaXR0ZW4oc2VsZik6CisgIGZvciBxIGluICgqKCcgJytxIGZvciBxIGluIEhPVCksJ1NFTEVDVCAxJyxOb25lLG9iamVjdCgpKToKKyAgIHNlbGYuYXNzZXJ0SXMoY2F0YWxvZ3VlX3NxbChxKSxxKQorIGRlZiB0ZXN0X3Bpbm5lZF9zaGFwZV9lcnJvcl9mYWlsc19jbG9zZWRfYmVmb3JlX2V4ZWN1dGlvbihzZWxmKToKKyAgd2l0aCBwYXRjaCgnYXBwLm1ldGFkYXRhX3JlYWQ5OS5fTE9PS1VQJywnbm90IHRoZSB2ZXJpZmllZCBsb29rdXAnKToKKyAgIHdpdGggc2VsZi5hc3NlcnRSYWlzZXMoVmFsdWVFcnJvcik6Y2F0YWxvZ3VlX3NxbChIT1RbMF0pCisKK2NsYXNzIExpZmV0aW1lQ29udHJhY3QodW5pdHRlc3QuVGVzdENhc2UpOgorIGRlZiB0ZXN0X3NhbWVfc25hcHNob3RfcmV1c2VzX29yaWdpbmFsX2tleV9idXRfbmV3X3JlcXVlc3RfcmV2YWxpZGF0ZXMoc2VsZik6CisgIHJhdz1SYXcoKTtxPUhPVFswXQorICB3aXRoIFJlYWRTbmFwc2hvdChyYXcpYXMgYzoKKyAgIHNlbGYuYXNzZXJ0RXF1YWwoYy5leGVjdXRlKHEpLmZldGNob25lKCksKGYuRVhQRUNURUQsKSkKKyAgIHNlbGYuYXNzZXJ0RXF1YWwoYy5leGVjdXRlKHEpLmZldGNob25lKCksKGYuRVhQRUNURUQsKSkKKyAgIHNlbGYuYXNzZXJ0RXF1YWwocmF3LmNhbGxzLFsoY2F0YWxvZ3VlX3NxbChxKSxOb25lKV0pCisgIG90aGVyPVJhdyhvdmVycmlkZXM9e3E6KCdkcmlmdCcsKX0pCisgIHdpdGggUmVhZFNuYXBzaG90KG90aGVyKWFzIGM6CisgICBzZWxmLmFzc2VydEVxdWFsKGMuZXhlY3V0ZShxKS5mZXRjaG9uZSgpLCgnZHJpZnQnLCkpCisgICBzZWxmLmFzc2VydEVxdWFsKG90aGVyLmNhbGxzLFsoY2F0YWxvZ3VlX3NxbChxKSxOb25lKV0pCisgZGVmIHRlc3Rfcm9sZV9jb21wYW55X3NuYXBzaG90X2luc3RhbmNlc19kb19ub3Rfc2hhcmVfcm93cyhzZWxmKToKKyAgcT1IT1RbMF0KKyAgZm9yIGV4cGVjdGVkIGluICgndGVuYW50IEEgcHJvb2YnLCd0ZW5hbnQgQiBwcm9vZicpOgorICAgcmF3PVJhdyhvdmVycmlkZXM9e3E6KGV4cGVjdGVkLCl9KQorICAgd2l0aCBSZWFkU25hcHNob3QocmF3KWFzIGM6c2VsZi5hc3NlcnRFcXVhbChjLmV4ZWN1dGUocSkuZmV0Y2hvbmUoKSwoZXhwZWN0ZWQsKSkKKyAgIHNlbGYuYXNzZXJ0RXF1YWwobGVuKHJhdy5jYWxscyksMSkKKyBkZWYgdGVzdF9lcnJvcl9pbnZhbGlkYXRlc19hbmRfcHJvcGFnYXRlc193aXRob3V0X29yaWdpbmFsX2ZhbGxiYWNrKHNlbGYpOgorICBjbGFzcyBCcm9rZW4oUmF3KToKKyAgIGRlZiBleGVjdXRlKHNlbGYscSxwPU5vbmUsKiprdyk6CisgICAgc2VsZi5jYWxscy5hcHBlbmQoKHEscCkpCisgICAgaWYgcT09Y2F0YWxvZ3VlX3NxbChIT1RbMF0pOnJhaXNlIFBlcm1pc3Npb25FcnJvcignc3ludGhldGljJykKKyAgICByZXR1cm4gQ3Vyc29yKChUcnVlLCkpCisgIHJhdz1Ccm9rZW4oKQorICB3aXRoIHNlbGYuYXNzZXJ0UmFpc2VzKFBlcm1pc3Npb25FcnJvcik6CisgICB3aXRoIFJlYWRTbmFwc2hvdChyYXcpYXMgYzpjLmV4ZWN1dGUoSE9UWzBdKQorICBzZWxmLmFzc2VydEVxdWFsKHJhdy5jYWxscyxbKGNhdGFsb2d1ZV9zcWwoSE9UWzBdKSxOb25lKV0pCisgIHNlbGYuYXNzZXJ0RmFsc2UoYy5fcmV1c2FibGUpO3NlbGYuYXNzZXJ0RXF1YWwoYy5yb3dzLHt9KQorICBzZWxmLmFzc2VydFRydWUocmF3LmNsb3NlZCkKKyBkZWYgdGVzdF9taXNzaW5nX3Jvd19pc19ub3RfY2FjaGVkKHNlbGYpOgorICByYXc9UmF3KG92ZXJyaWRlcz17SE9UWzBdOk5vbmV9KQorICB3aXRoIFJlYWRTbmFwc2hvdChyYXcpYXMgYzoKKyAgIHNlbGYuYXNzZXJ0SXNOb25lKGMuZXhlY3V0ZShIT1RbMF0pLmZldGNob25lKCkpCisgICBzZWxmLmFzc2VydElzTm9uZShjLmV4ZWN1dGUoSE9UWzBdKS5mZXRjaG9uZSgpKQorICBzZWxmLmFzc2VydEVxdWFsKGxlbihyYXcuY2FsbHMpLDIpCisgZGVmIHRlc3Rfb3V0c2lkZV9jb250ZXh0X29yX2FmdGVyX2VzY2FwZV91c2VzX29yaWdpbmFsX3N0YXRlbWVudChzZWxmKToKKyAgcmF3PVJhdygpCisgIGM9UmVhZFNuYXBzaG90KHJhdyk7Yy5leGVjdXRlKEhPVFswXSkKKyAgc2VsZi5hc3NlcnRFcXVhbChyYXcuY2FsbHNbLTFdLChIT1RbMF0sTm9uZSkpCisgIHJhdz1SYXcoKQorICB3aXRoIFJlYWRTbmFwc2hvdChyYXcpYXMgYzoKKyAgIGMuY3Vyc29yKCk7Yy5leGVjdXRlKEhPVFswXSkKKyAgIHNlbGYuYXNzZXJ0RXF1YWwocmF3LmNhbGxzWy0xXSwoSE9UWzBdLE5vbmUpKQorIGRlZiB0ZXN0X3Vua25vd25fcGFyYW1ldGVyc19hbmRfZXhlY3V0ZV9vcHRpb25zX3Bhc3NfdGhyb3VnaChzZWxmKToKKyAgY2xhc3MgQ2FwdHVyZShSYXcpOgorICAgZGVmIGV4ZWN1dGUoc2VsZixxLHA9Tm9uZSwqKmt3KToKKyAgICBzZWxmLmNhbGxzLmFwcGVuZCgocSxwLGt3KSk7cmV0dXJuIEN1cnNvcigoRmFsc2UsKSkKKyAgZm9yIHBhcmFtcyxrdyBpbiBbKCgpLHt9KSwoTm9uZSx7J3ByZXBhcmUnOkZhbHNlfSldOgorICAgcmF3PUNhcHR1cmUoKQorICAgd2l0aCBSZWFkU25hcHNob3QocmF3KWFzIGM6c2VsZi5hc3NlcnRFcXVhbChjLmV4ZWN1dGUoSE9UWzBdLHBhcmFtcywqKmt3KS5mZXRjaG9uZSgpLChGYWxzZSwpKQorICAgc2VsZi5hc3NlcnRFcXVhbChyYXcuY2FsbHMsWyhIT1RbMF0scGFyYW1zLGt3KV0pCisgZGVmIHRlc3RfZXZlcnlfZXhpc3RpbmdfY2F0YWxvZ3VlX2RyaWZ0X3JlbWFpbnNfZmFpbF9jbG9zZWQoc2VsZik6CisgIGZvciBxLHAsZSBpbiBmLmNhdGFsb2d1ZV9jaGVja3MoKToKKyAgIHdpdGggc2VsZi5zdWJUZXN0KHF1ZXJ5PWhhc2hsaWIuc2hhMjU2KHEuZW5jb2RlKCkpLmhleGRpZ2VzdCgpKToKKyAgICB3aXRoIFJlYWRTbmFwc2hvdChSYXcob3ZlcnJpZGVzPXtxOihOb25lLCl9KSlhcyBjOnNlbGYuYXNzZXJ0RmFsc2UoZi5yZWFkeShjKSkKKworaWYgX19uYW1lX189PSdfX21haW5fXyc6dW5pdHRlc3QubWFpbigpCmRpZmYgLS1naXQgYS9yZWJ1aWxkL3Rlc3RzL3Rlc3RfcmVhZF9zbmFwc2hvdDk1LnB5IGIvcmVidWlsZC90ZXN0cy90ZXN0X3JlYWRfc25hcHNob3Q5NS5weQppbmRleCAyMzhkM2JjMzQwMzg1MTc3YWM3NGE5YTM2YjFjYTBhNjYyYjRlYWYwLi42MzE2MmMxY2VlZDlkMGE5YjlhM2EzODFlZmVhYTdjMWE0NGM4MDZmIDEwMDY0NAotLS0gYS9yZWJ1aWxkL3Rlc3RzL3Rlc3RfcmVhZF9zbmFwc2hvdDk1LnB5CisrKyBiL3JlYnVpbGQvdGVzdHMvdGVzdF9yZWFkX3NuYXBzaG90OTUucHkKQEAgLTEzLDYgKzEzLDE1IEBAIGZyb20gdGVzdF9maW5hbmNpYWxfc3RhcnR1cDc0IGltcG9ydCBDb25uZWN0aW9uCiBjbGFzcyBSYXcoQ29ubmVjdGlvbik6CiAgZGVmIF9faW5pdF9fKHNlbGYsKmEsKiprdyk6CiAgIHN1cGVyKCkuX19pbml0X18oKmEsKiprdyk7c2VsZi5pbmZvPVNpbXBsZU5hbWVzcGFjZSh0cmFuc2FjdGlvbl9zdGF0dXM9VHJhbnNhY3Rpb25TdGF0dXMuSU5UUkFOUyk7c2VsZi5jbG9zZWQ9RmFsc2UKKyBkZWYgZXhlY3V0ZShzZWxmLHEscD1Ob25lLCoqa3dhcmdzKToKKyAgZnJvbSBhcHAubWV0YWRhdGFfcmVhZDk5IGltcG9ydCBjYXRhbG9ndWVfc3FsCisgIGZvciBvcmlnaW5hbCxwYXJhbXMsXyBpbiBmLmNhdGFsb2d1ZV9jaGVja3MoKToKKyAgIGlmIHEhPW9yaWdpbmFsIGFuZCBxPT1jYXRhbG9ndWVfc3FsKG9yaWdpbmFsKSBhbmQgcD09cGFyYW1zOgorICAgIGJlZm9yZT1sZW4oc2VsZi5jYWxscykKKyAgICByZXN1bHQ9c3VwZXIoKS5leGVjdXRlKG9yaWdpbmFsLHApCisgICAgc2VsZi5jYWxsc1tiZWZvcmU6XT1bKHEscCldCisgICAgcmV0dXJuIHJlc3VsdAorICByZXR1cm4gc3VwZXIoKS5leGVjdXRlKHEscCkKICBkZWYgX19lbnRlcl9fKHNlbGYpOnJldHVybiBzZWxmCiAgZGVmIF9fZXhpdF9fKHNlbGYsKmFyZ3MpOnNlbGYuY2xvc2VkPVRydWUKICBkZWYgY2xvc2Uoc2VsZik6c2VsZi5jbG9zZWQ9VHJ1ZQo='
FILES={'rebuild/app/metadata_read99.py': '35160c442c62da11cd256d549aca53f9fbd246996fc2e71cf86a57d3051af7af', 'rebuild/app/read_snapshot95.py': 'b063859738fec8bf0e27d40b53f00b28ab1fff6c610caddf17f9e631740e7a7b', 'rebuild/tests/test_metadata_read99.py': '65fde1cf9a08364c5e254457553f4a70bf7018393826c17b89773db047011ada', 'rebuild/tests/test_read_snapshot95.py': '2ed4d8237683774c6a0d70c8475ca7fffe268ddf6182380660f49e25cf0e3235'}
HERE=Path(__file__).resolve()
profiler=Path(os.environ['PERF_REUSED_HELPER']).resolve()
raw=profiler.read_bytes()
if hashlib.sha256(raw).hexdigest()!=PROFILER_SHA:raise SystemExit('profiler_pin')
spec=importlib.util.spec_from_file_location('owned_perf99',profiler)
p=importlib.util.module_from_spec(spec);spec.loader.exec_module(p)
p.P97=p.P98=BASE
# Internal legacy slots97/98 mean baseline/candidate, never releases97/98 here.
p.__file__=str(HERE)
p.PANEL=()
original_scope=p.scope
def scope(env=None):
 e=dict(os.environ if env is None else env)
 p.need(e.get('PROFILE_SCOPE')=='LAJUR_SYNTHETIC_READ99_CANDIDATE','scope')
 e['PROFILE_SCOPE']='LAJUR_SYNTHETIC_READ97_98'
 return original_scope(e)
p.scope=scope
def event_guard(event):
 pr=event.get('pull_request',{})
 p.need(pr.get('base',{}).get('sha')==BASE and pr.get('base',{}).get('ref')=='rilis/tampilan-ui99','event_base')
 p.need(pr.get('head',{}).get('repo',{}).get('full_name')=='hadimulyautama/lajur','event_fork')
 p.need(re.fullmatch('[0-9a-f]{40}',pr.get('head',{}).get('sha',''))is not None,'event_head')
p.event_guard=event_guard

def patch_bytes():
 data=base64.b64decode(PATCH_B64,validate=True)
 p.need(hashlib.sha256(data).hexdigest()==PATCH_SHA,'patch_pin')
 return data
def pin_source(path,sha):
 src=Path(path).resolve()
 base=Path(os.environ['PERF_BASELINE']).resolve();candidate=Path(os.environ['PERF_CANDIDATE']).resolve()
 p.need(src in (base,candidate) and base!=candidate and sha==BASE,'source_scope')
 p.need(p.proc(['git','-C',str(src),'rev-parse','HEAD']).strip()==BASE,'source_pin')
 if src==base:
  p.need(not p.proc(['git','-C',str(src),'status','--porcelain']).strip(),'dirty_baseline')
 else:
  changed=p.proc(['git','-C',str(src),'diff','--name-only','HEAD']).splitlines()
  p.need(set(changed)==set(FILES),'candidate_files')
  p.need(not p.proc(['git','-C',str(src),'ls-files','--others','--exclude-standard']).strip(),'untracked_candidate')
  p.need(all(hashlib.sha256((src/n).read_bytes()).hexdigest()==h for n,h in FILES.items()),'candidate_bytes')
 return src
p.pin_source=pin_source
def apply_candidate():
 p.scope();p.actual_event()
 base=pin_source(os.environ['PERF_BASELINE'],BASE)
 candidate=Path(os.environ['PERF_CANDIDATE']).resolve()
 p.need(candidate!=base and p.proc(['git','-C',str(candidate),'rev-parse','HEAD']).strip()==BASE,'candidate_base')
 p.need(not p.proc(['git','-C',str(candidate),'status','--porcelain']).strip(),'no_apply_retry')
 done=subprocess.run(['git','-C',str(candidate),'apply','--index','--whitespace=error','-'],input=patch_bytes(),capture_output=True)
 p.need(done.returncode==0,'candidate_apply')
 pin_source(candidate,BASE)

# Preserve the metrics-only validator; add just two pinned provenance fields.
original_valid=p.public_valid
def public_valid(value):
 if isinstance(value,dict):
  clean=dict(value)
  for name,want in [('baseline_sha',BASE),('candidate_patch_sha',PATCH_SHA)]:
   if name in clean:p.need(clean.pop(name)==want,'provenance')
  return original_valid(clean) and value
 return original_valid(value)
p.public_valid=public_valid
original_publish=p.publish
def publish(out,name,value):
 def relabel(v):
  if isinstance(v,list):return [relabel(x)for x in v]
  if isinstance(v,dict):
   return {k:(0 if x==97 else 1 if x==98 else x)if k=='variant'else relabel(x)for k,x in v.items()if k not in ('source97','source98')}
  return v
 value=relabel(value)
 if name=='metrics.json':value.update(baseline_sha=BASE,candidate_patch_sha=PATCH_SHA)
 if name=='integrity.json':
  private,_=p.scope();d=p.state(private)
  p.need(d.get('native_contract_passed')is True,'native_contract_required')
  value['schema_checks']=d['native_contract_checks']
 return original_publish(out,name,value)
p.publish=publish

def native_contract():
 private,_=p.scope();p.actual_event();d=p.state(private)
 p.need(d['prepared'] and not d.get('native_contract_passed'),'native_contract_scope')
 src=pin_source(os.environ['PERF_CANDIDATE'],BASE);p.load_app(src)
 from app import financial_startup74 as f
 from app.read_snapshot95 import ReadSnapshot
 from app.metadata_read99 import catalogue_sql,PINS
 from psycopg import sql
 hot=[q for q,params,e in f.catalogue_checks()if hashlib.sha256(q.encode()).hexdigest()in PINS]
 p.need(len(hot)==3,'hot_queries')
 checks=0
 for who in ('A','B'):
  with p.actor(private,d,who)as c:
   c.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY')
   role=c.execute('SELECT current_user,rolsuper,rolbypassrls FROM pg_roles WHERE rolname=current_user').fetchone()
   p.need(role==('lajur_pilot_'+who.lower(),False,False),'least_privilege');checks+=1
   own=c.execute('SELECT pengguna_id::text,perusahaan_id::text FROM lajur.konteks()').fetchone()
   p.need(own==(d['companies'][who]['actor'],d['companies'][who]['company']),'tenant_context');checks+=1
   other=d['companies']['B'if who=='A'else'A']['company']
   p.need(c.execute('SELECT count(*)FROM lajur.jurnal_manual WHERE perusahaan_id=%s',(other,)).fetchone()==(0,),'tenant_isolation');checks+=1
   for q,params,want in f.catalogue_checks():
    before=c.execute(q,params).fetchone()
    after=c.execute(catalogue_sql(q),params).fetchone()
    p.need(type(before)is tuple and len(before)==1 and type(before[0])is type(want)and before==(want,)and after==before,'catalogue_parity');checks+=1
 def readiness(who):
  raw=p.actor(private,d,who)
  raw.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY')
  with ReadSnapshot(raw)as c:return f.ready(c)
 # A fresh request must reject drift in the hottest catalogue; no cached PASS
 # may survive between requests. This changes COST only in the owned fixture,
 # restores it in finally, and never changes function body/ACL or business data.
 with p.admin(private)as c:
  row=c.execute("SELECT procost FROM pg_proc WHERE oid=to_regprocedure('lajur.registri_inti_keuangan74()')").fetchone()
  p.need(row is not None,'mutation_target')
  cost=row[0]
 try:
  p.need(all(readiness(who)for who in ('A','B')),'initial_readiness');checks+=2
  with p.admin(private)as c:c.execute(sql.SQL('ALTER FUNCTION lajur.registri_inti_keuangan74() COST {}').format(sql.Literal(cost+1)))
  p.need(all(readiness(who)is False for who in ('A','B')),'catalogue_drift_not_rejected');checks+=2
 finally:
  with p.admin(private)as c:c.execute(sql.SQL('ALTER FUNCTION lajur.registri_inti_keuangan74() COST {}').format(sql.Literal(cost)))
 p.need(all(readiness(who)for who in ('A','B')),'restored_readiness');checks+=2
 with p.admin(private)as c:p.need(p.fingerprints(c)==d['fingerprint_before'],'canonical_data_changed')
 d['native_contract_passed']=True;d['native_contract_checks']=checks;p.save_private(private,d)

def explain(args):
 private,_=p.scope();p.actual_event();d=p.state(private)
 p.need(d.get('native_contract_passed')is True,'native_contract_required')
 p.load_app(pin_source(args.source,BASE))
 from app import financial_startup74 as f
 from app.metadata_read99 import catalogue_sql,PINS
 plans=[]
 for who in ('A','B'):
  with p.actor(private,d,who)as c:
   c.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY')
   p.need((c.execute('SHOW jit').fetchone()[0]=='on')==d['jit'],'jit_changed')
   for q,params,want in f.catalogue_checks():
    if hashlib.sha256(q.encode()).hexdigest()not in PINS:continue
    for variant in (97,98,98,97):
     statement=q if variant==97 else catalogue_sql(q)
     document=c.execute('EXPLAIN (ANALYZE,BUFFERS,FORMAT JSON) '+statement,params).fetchone()[0][0]
     plan=document['Plan'];jit=document.get('JIT',{})
     plans.append(dict(variant=variant,tenant=who,page_size=20,query_id=p.digest(statement),planning_ms=document.get('Planning Time',0),execution_ms=document.get('Execution Time',0),actual_rows=plan.get('Actual Rows',0),shared_hit_blocks=plan.get('Shared Hit Blocks',0),shared_read_blocks=plan.get('Shared Read Blocks',0),jit_ms=jit.get('Timing',{}).get('Total',0),jit_functions=jit.get('Functions',0)))
 (private/'plans.private.json').write_bytes(p.json_bytes(plans))
 (private/'plans.private.json').chmod(0o600)
p.explain=explain

def self_test_delta():
 import unittest
 class Delta(unittest.TestCase):
  def test_exact_base_event_and_no_fork(self):
   e=dict(pull_request=dict(base=dict(sha=BASE,ref='rilis/tampilan-ui99'),head=dict(sha='a'*40,repo=dict(full_name='hadimulyautama/lajur'))))
   event_guard(e)
   for side,key,value in [('base','sha','b'*40),('base','ref','main'),('head','repo',dict(full_name='elsewhere/fork'))]:
    bad=json.loads(json.dumps(e));bad['pull_request'][side][key]=value
    with self.assertRaises(p.Held):event_guard(bad)
  def test_exact_embedded_patch_and_four_paths(self):
   text=patch_bytes().decode()
   paths=re.findall(r'^diff --git a/(\S+) b/\S+$',text,re.M)
   self.assertEqual(set(paths),set(FILES));self.assertEqual(len(paths),4)
   self.assertTrue(all(n.startswith(('rebuild/app/','rebuild/tests/'))for n in paths))
  def test_only_pinned_new_provenance_is_public(self):
   public_valid(dict(status='pass',baseline_sha=BASE,candidate_patch_sha=PATCH_SHA))
   with self.assertRaises(p.Held):public_valid(dict(status='pass',baseline_sha='x',candidate_patch_sha=PATCH_SHA))
   with self.assertRaises(p.Held):public_valid(dict(status='pass',credential='not permitted'))
  def test_mode_labels_do_not_claim_old_versions(self):
   captured=[]
   global original_publish
   real=original_publish
   try:
    original_publish=lambda out,name,v:captured.append(v)
    publish(None,'metrics.json',dict(source97=BASE,source98=BASE,summary=[dict(variant=97),dict(variant=98)]))
   finally:original_publish=real
   self.assertEqual(captured[0]['summary'],[dict(variant=0),dict(variant=1)])
   self.assertNotIn('source97',captured[0])
 result=unittest.TextTestRunner(verbosity=1).run(unittest.defaultTestLoader.loadTestsFromTestCase(Delta))
 p.need(result.wasSuccessful(),'adapter_delta')
 print(json.dumps(dict(status='pass',count=result.testsRun)))
if __name__=='__main__':
 try:
  if len(sys.argv)==2 and sys.argv[1]in ('apply','contract','self-test-delta'):
   {'apply':apply_candidate,'contract':native_contract,'self-test-delta':self_test_delta}[sys.argv[1]]()
  else:p.main()
 except Exception as error:
  reason=str(error)if isinstance(error,p.Held)and re.fullmatch('[a-z0-9_]+',str(error))else'driver_error'
  raise SystemExit('Scoped candidate profiler held: '+reason)from None
