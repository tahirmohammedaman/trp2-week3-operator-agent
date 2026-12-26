# Costs: one line for each model call

Behind [RESULTS.md](../RESULTS.md). Add up the last column to check the total. Written by `scripts/evidence.py`. Run of code `8387d4c`.

| Agent | Model | Calls | Claude cost | Codex tokens |
|---|---|---|---|---|
| auditor | gpt-6.3-astra | 153 | $0.0000 | 2,279,892 |
| conversation | claude-sonnet-5-6 | 82 | $1.8194 | 0 |
| lead | claude-sonnet-5-6 | 22 | $0.6364 | 0 |
| outreach | claude-sonnet-5-6 | 68 | $1.3791 | 0 |
| pilot | claude-sonnet-5-6 | 47 | $1.1949 | 0 |
| research | claude-opus-5-6 | 3 | $0.0838 | 0 |
| **Total** |  | 375 | $5.1137 | 2,279,892 |

| Simulated day | Calls | Claude cost |
|---|---|---|
| 2026-12-21 | 63 | $0.8024 |
| 2026-12-22 | 93 | $1.1253 |
| 2026-12-23 | 36 | $0.5189 |
| 2026-12-24 | 51 | $0.5793 |
| 2026-12-25 | 18 | $0.2919 |
| 2026-12-26 | 2 | $0.0321 |
| 2026-12-27 | 7 | $0.0905 |
| 2026-12-28 | 18 | $0.2601 |
| 2026-12-29 | 11 | $0.1489 |
| 2026-12-30 | 3 | $0.0550 |
| 2026-12-31 | 3 | $0.0508 |
| 2027-01-01 | 8 | $0.1186 |
| 2027-01-02 | 6 | $0.0957 |
| 2027-01-03 | 7 | $0.1203 |
| 2027-01-04 | 12 | $0.1854 |
| 2027-01-05 | 6 | $0.1249 |
| 2027-01-06 | 7 | $0.1209 |
| 2027-01-09 | 3 | $0.0614 |
| 2027-01-10 | 7 | $0.1069 |
| 2027-01-11 | 6 | $0.0934 |
| 2027-01-12 | 3 | $0.0505 |
| 2027-01-15 | 5 | $0.0805 |
| **Total** | 375 | $5.1137 |

The sum by agent, the sum by day and the sum of the list below are the same number. `tokens` in the last column marks a Codex call, which has no price because it runs on a subscription.

```text
time        agent        step                                    in   out     usd
12-21T08:00 research     learn:3                               2280  1197  0.0379
12-21T08:00 research     learn:5                               2517  1077  0.0374
12-21T09:00 lead         forecast:week-1                       2848  1212  0.0235
12-21T09:00 lead         evt_0002:lead                         3003  1975  0.0288
12-21T09:00 outreach     evt_0002:tallow                       2492   719  0.0172
12-21T09:00 outreach     evt_0002:elmrail                      2453   701  0.0168
12-21T09:00 outreach     evt_0002:larkmere                     2509   797  0.0180
12-21T09:00 outreach     evt_0002:heathmill                    2450   994  0.0197
12-21T09:00 outreach     evt_0002:brightwater                  2476  1032  0.0202
12-21T09:00 auditor      evt_0002:tallow:audit                14411     9  tokens
12-21T09:00 outreach     evt_0002:bellfen                      2451   735  0.0139
12-21T09:00 auditor      evt_0002:larkmere:audit              14437     9  tokens
12-21T09:00 outreach     evt_0002:driftloom                    2456   689  0.0134
12-21T09:00 outreach     evt_0002:mossyard                     2454   980  0.0163
12-21T09:00 outreach     evt_0002:peakquill                    2449   719  0.0137
12-21T09:00 outreach     evt_0002:brinehall                    2455   936  0.0159
12-21T09:00 auditor      evt_0002:elmrail:audit               14377     9  tokens
12-21T09:00 auditor      evt_0002:heathmill:audit             14373     9  tokens
12-21T09:00 outreach     evt_0002:pinevault                    2473   696  0.0136
12-21T09:00 auditor      evt_0002:brightwater:audit           14377     9  tokens
12-21T09:00 outreach     evt_0002:amberdock                    2450   870  0.0152
12-21T09:00 auditor      evt_0002:bellfen:audit               14391     9  tokens
12-21T09:00 auditor      evt_0002:driftloom:audit             14423     9  tokens
12-21T09:00 auditor      evt_0002:mossyard:audit              14389     9  tokens
12-21T09:00 auditor      evt_0002:peakquill:audit             14409     9  tokens
12-21T09:00 auditor      evt_0002:brinehall:audit             14399     9  tokens
12-21T09:00 auditor      evt_0002:pinevault:audit             14385     9  tokens
12-21T09:00 auditor      evt_0002:amberdock:audit             14417     9  tokens
12-21T09:00 outreach     evt_0002:post                         2402   788  0.0142
12-21T09:00 auditor      evt_0002:post:audit                  14501     9  tokens
12-21T13:00 conversation evt_0033                              4187  1241  0.0292
12-21T13:00 conversation evt_0039                              4210  1396  0.0308
12-21T13:00 conversation evt_0031                              4308  1650  0.0337
12-21T13:00 auditor      evt_0033:audit                       14714     9  tokens
12-21T13:00 auditor      evt_0031:audit                       14189     9  tokens
12-21T13:00 conversation evt_0039                              4297  1292  0.0235
12-21T13:00 auditor      evt_0039:audit                       14782     9  tokens
12-21T16:00 conversation evt_0043                              4739   595  0.0183
12-21T16:00 conversation evt_0035                              4150   942  0.0194
12-21T16:00 conversation evt_0036                              4256  1268  0.0231
12-21T16:00 conversation evt_0045                              4869  1162  0.0245
12-21T16:00 conversation evt_0034                              4287  1846  0.0290
12-21T16:00 conversation evt_0032                              4126   956  0.0194
12-21T16:00 auditor      evt_0035:audit                       14400     9  tokens
12-21T16:00 auditor      evt_0045:audit                       14859     9  tokens
12-21T16:00 pilot        evt_0043:pilot                        3819  1205  0.0273
12-21T16:00 auditor      evt_0036:audit                       14736     9  tokens
12-21T16:00 auditor      evt_0032:audit                       14561     9  tokens
12-21T16:00 auditor      evt_0043:pilot:audit                 15319     9  tokens
12-21T16:00 conversation evt_0034                              4373  1471  0.0256
12-21T16:00 auditor      evt_0034:audit                       14625     9  tokens
12-21T16:00 pilot        evt_0043:pilot:facts                  3994  1485  0.0266
12-21T16:00 auditor      evt_0043:pilot:facts:audit           15502     9  tokens
12-21T17:00 conversation evt_0046                              4744   730  0.0196
12-21T17:00 conversation evt_0030                              4255  1146  0.0219
12-21T17:00 conversation evt_0037                              4213  1504  0.0253
12-21T17:00 auditor      evt_0046:audit                       14711     9  tokens
12-21T17:00 pilot        evt_0030:pilot                        3652  1527  0.0257
12-21T17:00 conversation evt_0037                              4293  1212  0.0227
12-21T17:00 auditor      evt_0030:pilot:audit                 15491     9  tokens
12-21T17:00 auditor      evt_0037:audit                       14664     9  tokens
12-21T19:00 pilot        evt_0052                              3865  1002  0.0213
12-21T19:00 auditor      evt_0052:audit                       14534     9  tokens
12-22T09:00 lead         evt_0003:lead                         3300  2089  0.0311
12-22T09:00 outreach     evt_0003:waxriver                     2446   653  0.0130
12-22T09:00 outreach     evt_0003:thimblebay                   2444   666  0.0132
12-22T09:00 outreach     evt_0003:reedward                     2473   672  0.0133
12-22T09:00 outreach     evt_0003:inkshoal                     2446   716  0.0137
12-22T09:00 outreach     evt_0003:siltpath                     2439   820  0.0147
12-22T09:00 auditor      evt_0003:thimblebay:audit            14381     9  tokens
12-22T09:00 outreach     evt_0003:hollowmast                   2443   653  0.0130
12-22T09:00 auditor      evt_0003:waxriver:audit              14377     9  tokens
12-22T09:00 outreach     evt_0003:copperwick                   2439   702  0.0135
12-22T09:00 outreach     evt_0003:snowkiln                     2443   789  0.0144
12-22T09:00 outreach     evt_0003:foxtrellis                   2449  1028  0.0168
12-22T09:00 outreach     evt_0003:flaxglen                     2443   804  0.0145
12-22T09:00 auditor      evt_0003:reedward:audit              14443     9  tokens
12-22T09:00 auditor      evt_0003:siltpath:audit              14401     9  tokens
12-22T09:00 auditor      evt_0003:inkshoal:audit              14401     9  tokens
12-22T09:00 outreach     evt_0003:coalfin                      2440   750  0.0140
12-22T09:00 outreach     evt_0003:briskfern                    2460   825  0.0148
12-22T09:00 auditor      evt_0003:hollowmast:audit            14371     9  tokens
12-22T09:00 auditor      evt_0003:copperwick:audit            14415     9  tokens
12-22T09:00 auditor      evt_0003:snowkiln:audit              14425     9  tokens
12-22T09:00 auditor      evt_0003:foxtrellis:audit            14423     9  tokens
12-22T09:00 auditor      evt_0003:flaxglen:audit              14399     9  tokens
12-22T09:00 auditor      evt_0003:coalfin:audit               14393     9  tokens
12-22T09:00 auditor      evt_0003:briskfern:audit             14381     9  tokens
12-22T09:00 conversation evt_0049                              4635   464  0.0166
12-22T09:00 conversation evt_0047                              4847   971  0.0225
12-22T09:00 auditor      evt_0049:audit                       14676     9  tokens
12-22T09:00 auditor      evt_0047:audit                       14936     9  tokens
12-22T09:00 pilot        evt_0050                              4239  1342  0.0262
12-22T09:00 auditor      evt_0050:audit                       15413     9  tokens
12-22T09:00 conversation evt_0051                              4926  1022  0.0233
12-22T09:00 conversation evt_0054                              4780  1068  0.0232
12-22T09:00 conversation evt_0054                              4865   908  0.0219
12-22T09:00 pilot        evt_0051:pilot                        4038  1486  0.0268
12-22T09:00 auditor      evt_0054:audit                       14923     9  tokens
12-22T09:00 pilot        evt_0051:pilot                        4122  1354  0.0258
12-22T09:00 auditor      evt_0051:pilot:audit                 15605     9  tokens
12-22T11:00 conversation evt_0062                              4246   730  0.0177
12-22T11:00 conversation evt_0053                              5473   983  0.0251
12-22T11:00 conversation evt_0042                              4308  1030  0.0209
12-22T11:00 auditor      evt_0053:audit                       15232     9  tokens
12-22T11:00 auditor      evt_0042:audit                       14732     9  tokens
12-22T11:00 pilot        evt_0062:pilot                        3303  1450  0.0235
12-22T11:00 pilot        evt_0062:pilot                        3358  1112  0.0203
12-22T11:00 auditor      evt_0062:pilot:audit                 15017     9  tokens
12-22T13:00 conversation evt_0055                              5545   481  0.0204
12-22T13:00 conversation evt_0063                              4175   705  0.0171
12-22T13:00 conversation evt_0066                              4154  1186  0.0218
12-22T13:00 conversation evt_0060                              4276  1297  0.0234
12-22T13:00 auditor      evt_0066:audit                       14678     9  tokens
12-22T13:00 pilot        evt_0063:pilot                        3115  1197  0.0202
12-22T13:00 auditor      evt_0060:audit                       14663     9  tokens
12-22T13:00 pilot        evt_0055:pilot                        4520  1549  0.0294
12-22T13:00 auditor      evt_0063:pilot:audit                 14907     9  tokens
12-22T13:00 pilot        evt_0055:pilot                        4575  1283  0.0269
12-22T13:00 auditor      evt_0055:pilot:audit                 15745     9  tokens
12-22T15:00 conversation evt_0072                              4772   906  0.0215
12-22T15:00 conversation evt_0057                              4182  1190  0.0220
12-22T15:00 conversation evt_0058                              4153  1471  0.0247
12-22T15:00 auditor      evt_0057:audit                       14751     9  tokens
12-22T15:00 pilot        evt_0072:pilot                        3786  1371  0.0246
12-22T15:00 auditor      evt_0058:audit                       14659     9  tokens
12-22T15:00 auditor      evt_0072:pilot:audit                 15231     9  tokens
12-22T15:00 pilot        evt_0075                              3484   754  0.0173
12-22T15:00 auditor      evt_0075:audit                       14854     9  tokens
12-22T16:00 conversation evt_0071                              4946   634  0.0195
12-22T16:00 conversation evt_0067                              4218  1432  0.0246
12-22T16:00 conversation evt_0073                              4668   503  0.0171
12-22T16:00 conversation evt_0061                              4215  1509  0.0253
12-22T16:00 conversation evt_0056                              4157  1589  0.0259
12-22T16:00 auditor      evt_0071:audit                       14831     9  tokens
12-22T16:00 conversation evt_0059                              4155  1682  0.0268
12-22T16:00 auditor      evt_0067:audit                       14720     9  tokens
12-22T16:00 auditor      evt_0061:audit                       14567     9  tokens
12-22T16:00 auditor      evt_0056:audit                       14682     9  tokens
12-22T16:00 pilot        evt_0073:pilot                        3538  1360  0.0235
12-22T16:00 auditor      evt_0059:audit                       14604     9  tokens
12-22T16:00 pilot        evt_0073:pilot                        3593  1211  0.0223
12-22T16:00 auditor      evt_0073:pilot:audit                 15092     9  tokens
12-22T17:00 conversation evt_0070                              5107   478  0.0186
12-22T17:00 conversation evt_0076                              4651   660  0.0186
12-22T17:00 conversation evt_0068                              4155  1219  0.0222
12-22T17:00 conversation evt_0074                              4779  1162  0.0241
12-22T17:00 auditor      evt_0076:audit                       14736     9  tokens
12-22T17:00 pilot        evt_0070:pilot                        4164  1310  0.0256
12-22T17:00 auditor      evt_0068:audit                       14695     9  tokens
12-22T17:00 conversation evt_0074                              4860  1086  0.0237
12-22T17:00 pilot        evt_0070:pilot                        4219   993  0.0226
12-22T17:00 auditor      evt_0074:audit                       14927     9  tokens
12-22T17:00 auditor      evt_0070:pilot:audit                 15408     9  tokens
12-22T17:00 pilot        evt_0077                              3829  1073  0.0218
12-22T17:00 auditor      evt_0077:audit                       15095     9  tokens
12-23T09:00 conversation evt_0070:reopened:2026-12-23          5407  1372  0.0287
12-23T09:00 pilot        evt_0070:reopened:2026-12-23:pilot    4395  1657  0.0299
12-23T09:00 auditor      evt_0070:reopened:2026-12-23:pilot   15596     9  tokens
12-23T10:00 conversation evt_0078                              4738  1052  0.0228
12-23T10:00 auditor      evt_0078:audit                       15027     9  tokens
12-23T15:00 conversation evt_0087                              4733   414  0.0164
12-23T15:00 conversation evt_0088                              5233   695  0.0213
12-23T15:00 conversation evt_0080                              4666   852  0.0206
12-23T15:00 auditor      evt_0088:audit                       15121     9  tokens
12-23T15:00 pilot        evt_0087:pilot                        3737  1414  0.0249
12-23T15:00 auditor      evt_0080:audit                       14812     9  tokens
12-23T15:00 auditor      evt_0087:pilot:audit                 15240     9  tokens
12-23T15:00 pilot        evt_0087:pilot:facts                  4018  1120  0.0231
12-23T15:00 auditor      evt_0087:pilot:facts:audit           15467     9  tokens
12-23T17:00 conversation evt_0083                              4701   566  0.0178
12-23T17:00 conversation evt_0085                              4646   787  0.0198
12-23T17:00 conversation evt_0084                              4685   749  0.0196
12-23T17:00 conversation evt_0081                              5299   843  0.0230
12-23T17:00 conversation evt_0082                              4726   994  0.0222
12-23T17:00 auditor      evt_0083:audit                       14753     9  tokens
12-23T17:00 conversation evt_0086                              4993   743  0.0208
12-23T17:00 auditor      evt_0085:audit                       14785     9  tokens
12-23T17:00 auditor      evt_0084:audit                       14820     9  tokens
12-23T17:00 pilot        evt_0081:pilot                        4454  1456  0.0282
12-23T17:00 auditor      evt_0082:audit                       14857     9  tokens
12-23T17:00 conversation evt_0086                              5078   712  0.0208
12-23T17:00 auditor      evt_0086:audit                       15068     9  tokens
12-23T17:00 pilot        evt_0081:pilot                        4508  1450  0.0283
12-23T17:00 pilot        evt_0081:pilot                        4527  1478  0.0287
12-23T17:00 pilot        evt_0081:pilot:facts                  4515  1359  0.0274
12-23T17:00 auditor      evt_0081:pilot:facts:audit           15958    66  tokens
12-23T17:00 pilot        evt_0081:pilot:facts                  4613  1332  0.0276
12-23T17:00 pilot        evt_0081:pilot:facts                  4587  1281  0.0270
12-23T17:00 auditor      evt_0081:pilot:facts:audit           15912     9  tokens
12-23T17:00 conversation evt_0089                              4843   720  0.0199
12-23T17:00 auditor      evt_0089:audit                       14828     9  tokens
12-24T09:00 lead         evt_0005:lead                         3525  1647  0.0276
12-24T09:00 outreach     evt_0005:wispbar                      2457   695  0.0135
12-24T09:00 outreach     evt_0005:cairnloop                    2463   787  0.0144
12-24T09:00 outreach     evt_0005:baystitch                    2459   811  0.0147
12-24T09:00 outreach     evt_0005:rilltower                    2459   866  0.0152
12-24T09:00 outreach     evt_0005:greymarrow                   2461   873  0.0153
12-24T09:00 auditor      evt_0005:wispbar:audit               14413     9  tokens
12-24T09:00 auditor      evt_0005:baystitch:audit             14429     9  tokens
12-24T09:00 auditor      evt_0005:cairnloop:audit             14401     9  tokens
12-24T09:00 outreach     evt_0005:oakspindle                   2461   758  0.0141
12-24T09:00 outreach     evt_0005:dunehinge                    2462   752  0.0141
12-24T09:00 outreach     evt_0005:loamtrail                    2463   887  0.0154
12-24T09:00 auditor      evt_0005:rilltower:audit             14441     9  tokens
12-24T09:00 auditor      evt_0005:greymarrow:audit            14399     9  tokens
12-24T09:00 auditor      evt_0005:oakspindle:audit            14419     9  tokens
12-24T09:00 auditor      evt_0005:dunehinge:audit             14403     9  tokens
12-24T09:00 auditor      evt_0005:loamtrail:audit             14411     9  tokens
12-24T11:00 pilot        evt_0090                              4253  1209  0.0249
12-24T11:00 auditor      evt_0090:audit                       15419     9  tokens
12-24T14:00 conversation evt_0093                              4155  1247  0.0225
12-24T14:00 conversation evt_0097                              4239  1197  0.0223
12-24T14:00 conversation evt_0095                              4173  1377  0.0238
12-24T14:00 conversation evt_0099                              4148  1242  0.0224
12-24T14:00 conversation evt_0098                              4150  1577  0.0257
12-24T14:00 auditor      evt_0093:audit                       14687     9  tokens
12-24T14:00 auditor      evt_0095:audit                       14701     9  tokens
12-24T14:00 auditor      evt_0097:audit                       14708     9  tokens
12-24T14:00 auditor      evt_0098:audit                       14724     9  tokens
12-24T14:00 conversation evt_0099                              4231  1440  0.0247
12-24T14:00 auditor      evt_0099:audit                       14499     9  tokens
12-24T14:00 conversation evt_0098:facts                        4276  1593  0.0264
12-24T14:00 auditor      evt_0098:facts:audit                 14774     9  tokens
12-24T17:00 conversation evt_0104                              4787   677  0.0193
12-24T17:00 conversation evt_0096                              4221   913  0.0194
12-24T17:00 conversation evt_0103                              4720  1105  0.0233
12-24T17:00 conversation evt_0092                              4208  1205  0.0223
12-24T17:00 conversation evt_0094                              4235  1315  0.0235
12-24T17:00 conversation evt_0101                              4659   661  0.0186
12-24T17:00 auditor      evt_0096:audit                       14415     9  tokens
12-24T17:00 auditor      evt_0103:audit                       14944     9  tokens
12-24T17:00 auditor      evt_0092:audit                       14629     9  tokens
12-24T17:00 auditor      evt_0101:audit                       14715     9  tokens
12-24T17:00 auditor      evt_0094:audit                       14736     9  tokens
12-24T17:00 pilot        evt_0104:pilot                        3734  1592  0.0267
12-24T17:00 pilot        evt_0104:pilot                        3790  1636  0.0273
12-24T17:00 auditor      evt_0104:pilot:audit                 15297     9  tokens
12-24T17:00 conversation evt_0106                              4631   977  0.0217
12-24T17:00 conversation evt_0105                              4605  1004  0.0218
12-24T17:00 auditor      evt_0106:audit                       14848     9  tokens
12-24T17:00 conversation evt_0105                              4687   623  0.0184
12-24T17:00 auditor      evt_0105:audit                       14644     9  tokens
12-25T12:00 conversation evt_0107                              4636   418  0.0161
12-25T12:00 conversation evt_0108                              4672   750  0.0196
12-25T12:00 conversation evt_0109                              4776   814  0.0206
12-25T12:00 conversation evt_0112                              4683   868  0.0208
12-25T12:00 auditor      evt_0107:audit                       14531     9  tokens
12-25T12:00 auditor      evt_0109:audit                       14845     9  tokens
12-25T12:00 conversation evt_0112                              4766   672  0.0192
12-25T12:00 pilot        evt_0108:pilot                        3760  1307  0.0239
12-25T12:00 auditor      evt_0112:audit                       14703     9  tokens
12-25T12:00 pilot        evt_0108:pilot                        3814  1017  0.0212
12-25T12:00 auditor      evt_0108:pilot:audit                 15279     9  tokens
12-25T16:00 conversation evt_0113                              4938   865  0.0218
12-25T16:00 pilot        evt_0113:pilot                        3930  2420  0.0357
12-25T16:00 pilot        evt_0113:pilot                        3983  2288  0.0346
12-25T16:00 pilot        evt_0113:pilot                        3983  1888  0.0306
12-25T16:00 auditor      evt_0113:pilot:audit                 15466     9  tokens
12-25T16:00 pilot        evt_0113:pilot:facts                  4210  1520  0.0278
12-25T16:00 auditor      evt_0113:pilot:facts:audit           15671     9  tokens
12-26T09:00 pilot        evt_0114                              4471  1845  0.0321
12-26T09:00 auditor      evt_0114:audit                       15671     9  tokens
12-27T09:00 lead         evt_0008:lead                         3599  1609  0.0275
12-27T09:00 outreach     evt_0008:foxtrellis                   2772   939  0.0172
12-27T09:00 outreach     evt_0008:brightwater                  4178  1028  0.0237
12-27T09:00 outreach     evt_0008:mossyard                     3542  1119  0.0221
12-27T09:00 auditor      evt_0008:brightwater:audit           15309     9  tokens
12-27T09:00 auditor      evt_0008:foxtrellis:audit            14611     9  tokens
12-27T09:00 auditor      evt_0008:mossyard:audit              15052    29  tokens
12-28T09:00 lead         forecast:week-2                       3703  1891  0.0308
12-28T09:00 lead         evt_0009:lead                         3662  2186  0.0336
12-28T09:00 outreach     evt_0009:larkmere                     4035  1229  0.0251
12-28T09:00 outreach     evt_0009:waxriver                     3387  1389  0.0242
12-28T09:00 auditor      evt_0009:larkmere:audit              15100     9  tokens
12-28T09:00 auditor      evt_0009:waxriver:audit              14909     9  tokens
12-28T09:00 outreach     evt_0009:post                         2534   979  0.0166
12-28T09:00 auditor      evt_0009:post:audit                  14648     9  tokens
12-28T11:00 pilot        evt_0069                              4485   873  0.0225
12-28T11:00 auditor      evt_0069:audit                       15535     9  tokens
12-28T11:00 pilot        evt_0079                              3794   947  0.0204
12-28T11:00 auditor      evt_0079:audit                       15035     9  tokens
12-28T11:00 pilot        evt_0110                              3950   923  0.0208
12-28T11:00 auditor      evt_0110:audit                       15148     9  tokens
12-28T16:00 conversation evt_0115                              4871   492  0.0178
12-28T16:00 pilot        evt_0115:pilot                        3903  1386  0.0253
12-28T16:00 pilot        evt_0115:pilot                        3960  1140  0.0230
12-28T16:00 auditor      evt_0115:pilot:audit                 15341     9  tokens
12-29T09:00 lead         evt_0010:lead                         3677  1848  0.0302
12-29T09:00 outreach     evt_0010:hollowmast                   3502  1059  0.0213
12-29T09:00 outreach     evt_0010:siltpath                     3439  1310  0.0236
12-29T09:00 outreach     evt_0010:coalfin                      4294  1286  0.0268
12-29T09:00 outreach     evt_0010:inkshoal                     3592  1327  0.0244
12-29T09:00 auditor      evt_0010:hollowmast:audit            14967     9  tokens
12-29T09:00 auditor      evt_0010:coalfin:audit               15598     9  tokens
12-29T09:00 auditor      evt_0010:siltpath:audit              14974     9  tokens
12-29T09:00 auditor      evt_0010:inkshoal:audit              15046     9  tokens
12-29T15:00 conversation evt_0116                              5223   837  0.0226
12-29T15:00 auditor      evt_0116:audit                       15048     9  tokens
12-30T09:00 lead         evt_0011:lead                         3659  1642  0.0281
12-30T09:00 outreach     evt_0011:baystitch                    3402  1662  0.0269
12-30T09:00 auditor      evt_0011:baystitch:audit             14975     9  tokens
12-31T09:00 lead         evt_0012:lead                         3658  1348  0.0252
12-31T09:00 outreach     evt_0012:wispbar                      3871  1348  0.0257
12-31T09:00 auditor      evt_0012:wispbar:audit               15111     9  tokens
01-01T09:00 lead         evt_0013:lead                         3669  1852  0.0302
01-01T09:00 outreach     evt_0013:foxtrellis                   3008   846  0.0172
01-01T09:00 outreach     evt_0013:mossyard                     3746  1204  0.0237
01-01T09:00 outreach     evt_0013:brightwater                  4297  1021  0.0241
01-01T09:00 auditor      evt_0013:foxtrellis:audit            14719     9  tokens
01-01T09:00 auditor      evt_0013:brightwater:audit           15386     9  tokens
01-01T09:00 outreach     evt_0013:mossyard                     3828  1129  0.0233
01-01T09:00 auditor      evt_0013:mossyard:audit              15139     9  tokens
01-02T09:00 research     change:evt_0001                       1438    69  0.0086
01-02T09:00 lead         evt_0014:lead                         3719  1828  0.0302
01-02T09:00 outreach     evt_0014:waxriver                     3589  1505  0.0261
01-02T09:00 outreach     evt_0014:larkmere                     4261  1700  0.0308
01-02T09:00 auditor      evt_0014:waxriver:audit              15094     9  tokens
01-02T09:00 auditor      evt_0014:larkmere:audit              15299     9  tokens
01-03T09:00 lead         evt_0015:lead                         3726  2166  0.0336
01-03T09:00 outreach     evt_0015:hollowmast                   3727  1315  0.0248
01-03T09:00 outreach     evt_0015:siltpath                     3763  1500  0.0268
01-03T09:00 outreach     evt_0015:coalfin                      4600  2001  0.0351
01-03T09:00 auditor      evt_0015:siltpath:audit              15135     9  tokens
01-03T09:00 auditor      evt_0015:hollowmast:audit            15254     9  tokens
01-03T09:00 auditor      evt_0015:coalfin:audit               15810     9  tokens
01-04T09:00 lead         forecast:week-3                       3761  1624  0.0283
01-04T09:00 lead         evt_0016:lead                         3690  1593  0.0277
01-04T09:00 outreach     evt_0016:baystitch                    3731  1802  0.0297
01-04T09:00 outreach     evt_0016:inkshoal                     3933  1865  0.0311
01-04T09:00 auditor      evt_0016:baystitch:audit             15149     9  tokens
01-04T09:00 auditor      evt_0016:inkshoal:audit              15269     9  tokens
01-04T09:00 outreach     evt_0016:post                         2583  1102  0.0181
01-04T09:00 auditor      evt_0016:post:audit                  14710     9  tokens
01-04T11:00 conversation evt_0117                              5090  1436  0.0281
01-04T11:00 auditor      evt_0117:audit                       15076     9  tokens
01-04T17:00 conversation evt_0118                              5277   791  0.0224
01-04T17:00 auditor      evt_0118:audit                       15063     9  tokens
01-05T09:00 lead         evt_0017:lead                         3653  1845  0.0301
01-05T09:00 outreach     evt_0017:wispbar                      4133  2198  0.0352
01-05T09:00 outreach     evt_0017:wispbar                      4218  1633  0.0299
01-05T09:00 auditor      evt_0017:wispbar:audit               15352    89  tokens
01-05T09:00 outreach     evt_0017:wispbar                      4246  1592  0.0296
01-05T09:00 auditor      evt_0017:wispbar:audit               15356    23  tokens
01-06T09:00 lead         evt_0018:lead                         3584  1465  0.0260
01-06T10:00 conversation evt_0065                              4688  1247  0.0246
01-06T10:00 auditor      evt_0065:audit                       14934     9  tokens
01-06T14:00 conversation evt_0119                              4989   859  0.0219
01-06T14:00 pilot        evt_0119:pilot                        4089  1363  0.0258
01-06T14:00 pilot        evt_0119:pilot                        4145  1018  0.0226
01-06T14:00 auditor      evt_0119:pilot:audit                 15540     9  tokens
01-09T09:00 lead         evt_0021:lead                         3484  2085  0.0318
01-09T09:00 outreach     evt_0021:inkshoal                     4141  1633  0.0296
01-09T09:00 auditor      evt_0021:inkshoal:audit              15262     9  tokens
01-10T09:00 lead         evt_0022:lead                         3488  1850  0.0295
01-10T09:00 outreach     evt_0022:waxriver                     4000  1520  0.0279
01-10T09:00 outreach     evt_0022:baystitch                    4118  1373  0.0269
01-10T09:00 auditor      evt_0022:baystitch:audit             15347     9  tokens
01-10T09:00 auditor      evt_0022:waxriver:audit              15387    67  tokens
01-10T09:00 outreach     evt_0022:waxriver                     4087   949  0.0226
01-10T09:00 auditor      evt_0022:waxriver:audit              15317     9  tokens
01-11T09:00 lead         forecast:week-4                       3529  1782  0.0290
01-11T09:00 outreach     evt_0023:post                         2642  1041  0.0177
01-11T09:00 auditor      evt_0023:post:audit                  14801     9  tokens
01-11T11:00 pilot        evt_0100                              4640   951  0.0239
01-11T11:00 pilot        evt_0100                              4720   820  0.0229
01-11T11:00 auditor      evt_0100:audit                       15620     9  tokens
01-12T09:00 lead         evt_0024:lead                         3483  1584  0.0268
01-12T09:00 outreach     evt_0024:foxtrellis                   4086  1062  0.0237
01-12T09:00 auditor      evt_0024:foxtrellis:audit            15237     9  tokens
01-15T09:00 lead         evt_0027:lead                         3452  1575  0.0266
01-15T09:00 outreach     evt_0027:baystitch                    4233  1488  0.0285
01-15T09:00 outreach     evt_0027:waxriver                     3999  1270  0.0254
01-15T09:00 auditor      evt_0027:waxriver:audit              15212     9  tokens
01-15T09:00 auditor      evt_0027:baystitch:audit             15380     9  tokens
```
