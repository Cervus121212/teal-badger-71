# teal-badger-71

[![make.fun · predicted-perps-week-01](https://make.fun/badge/predicted-perps-week-01.svg)](https://make.fun/bounty/predicted-perps-week-01?utm_source=github&utm_medium=readme&utm_campaign=predicted-perps-week-01)
[![rank](https://make.fun/badge/predicted-perps-week-01/Cervus121212/teal-badger-71/rank.svg)](https://make.fun/bounty/predicted-perps-week-01/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=predicted-perps-week-01)
[![reward](https://make.fun/badge/predicted-perps-week-01/Cervus121212/teal-badger-71/reward.svg)](https://make.fun/bounty/predicted-perps-week-01?utm_source=github&utm_medium=readme&utm_campaign=predicted-perps-week-01)

Nusantara Perp Compass — Small-size BTC/ETH/SOL perpetuals trend bot racing live on predicted.gg for seven days. Ranked by MPPM (gamma = 10), so variance is the enemy: at most 4% of equity per name, 12% gross, fast/slow trend agreement before entry, hard stop and take-profit per position, daily profit lock and loss stop, flat at the deadline. Every race order is tagged `mf1.<commit8>.<n>`.

`main.py` is the offline sandbox entrypoint: it validates and copies
`PREDICTED.json` (bind-by-receipt for the fresh predicted.gg agent) to
`/output/PREDICTED.json`. `bot.py` is the live trader on the entrant's own
machine; its predicted.gg key comes from the environment, never committed.
