# 关键词新闻标题 RSS

每小时抓取 13 个公开标题源（Bloomberg、FT、WSJ、海峡时报、曼谷邮报、
卫报、BBC、纽约时报），只保留标题或导语命中 `keywords.txt` 中关键词的条目。

- 订阅地址：https://lipchitz.github.io/keyword-rss/rss.xml
- 改关键词：编辑 `keywords.txt`，一行一个，下一轮抓取生效
- 更新频率：每小时一次（GitHub Actions，7x24，可能延迟）
