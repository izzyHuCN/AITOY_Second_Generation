# 4GB内容预算与首批收集

4GB是目标卡容量，不是必须下载4GB。按十进制4,000,000,000B规划；先预留0.8GB维护余量是本项目预算选择，实际FAT32可用容量、8/16GB兼容性仍待实卡。故事存UTF-8原文/索引/段清单并现场TTS，BGM存完整压缩音频，不存整篇故事PCM。

举例：100首×180秒×128kbps=288MB；1000篇×30KB=30MB，合计约318MB（未计索引/署名等）。容量不是首要瓶颈，不靠重复音频或未审文字填满。4GB不会改善ASR、日常聊天分支或音色。

## 已实际下载，未入正式卡包

4份原文和3首完整录音，共7个源文件、20,981,835B；逐文件SHA/URL在INTAKE_CATALOG.json。保留原文件，不截短拼长，不写现役tf-card。

|故事|来源|需要编辑审读的地方|
|---|---|---|
|The Tailor of Gloucester|[Project Gutenberg14868](https://www.gutenberg.org/ebooks/14868)|Christmas题材；原版古词和Gloucester专名需改写/G2P，不能直接当现有词典已支持。|
|The Tale of Peter Rabbit|[14838](https://www.gutenberg.org/ebooks/14838)|追赶危险、父亲被做成派等需适龄审读。|
|The Tale of Benjamin Bunny|[14407](https://www.gutenberg.org/ebooks/14407)|体罚/冒险情节待处理，不按知名度默认适龄。|
|The Velveteen Rabbit|[11757](https://www.gutenberg.org/ebooks/11757)|疾病、失落、焚烧玩具及幻想变真，需温和处理与虚构范围说明。|

Gutenberg标注美国公版，原文含其电子书条款；不据此承诺全球权利或现代改编/插图/录音也免费。只作为原文研究起点，未复制现代商业改编。

|BGM录音|创作者/原始页|实际完整文件时长|
|---|---|---|
|We Wish you a Merry Christmas|[Kevin MacLeod/USUAN1100369](https://incompetech.com/music/royalty-free/index.html?isrc=USUAN1100369)|2:17.97|
|Deck the Halls A|[USUAN1100263](https://incompetech.com/music/royalty-free/index.html?isrc=USUAN1100263)|4:07.51|
|Sneaky Snitch|[USUAN1100772](https://incompetech.com/music/royalty-free/index.html?isrc=USUAN1100772)|2:16.55|

来源是作者当前站点pieces.json、真实下载链接和[许可页](https://incompetech.com/music/royalty-free/licenses/)，其署名生成器写CC BY4.0，免费路线要求署名；无署名标准许可另购。本轮只收集及静音完整解码，不试听、不直接入产品。需保存正确曲名/作者/许可URL和修改记录，确认玩偶/卡包中的署名交付方式及逐曲听审。作曲公版与这份录音的授权分开。

FreePD官网现已声明关闭，作为不可用来源记录，不沿用旧推荐地址下载。Musopen可作后续入口，但逐份演奏录音还须看具体权利，不能只凭站点口号批量认定可商用。

## 入库门槛与分工

每批先审来源/版本/语言/适龄/恐怖暴力及权利；再做标题别名、完整语义分句、真实G2P/OOV、5秒槽上限、实际总时长、响度/拼接、取消/卡包SHA，最后人工听审。源文件数和已接受产品内容数分别登记；当前这7个新素材接受数为0。

Harness只做冻结命令下的下载/清单/哈希/格式与回归；Codex负责来源判读、改写、音色/硬件选择与验收。本轮已给Harness004机械单，其真实回执已独核，不并发派重叠任务。下一批内容可在确定输入列表和唯一输出目录后再委派。
