# iPhone 日历订阅仓库（SiYanCart/Calandar）

基于 GitHub 托管与自动更新的 **iPhone / macOS 日历（`.ics`）订阅套件**，将不同类别的日期拆分为 **4 个独立日历**，方便在 iPhone「日历」中分别开关、设置不同颜色与提醒。

当前已完整覆盖 **2026–2027 年**（云南大学校历覆盖 2025–2026 春季及 2026–2027 全学年），并配置了 **GitHub Actions** 定期自动检查与重新生成。

---

## 订阅链接一览（4 个独立日历）

| 日历名称 | 默认配色 | 覆盖内容 | 日程数 | iPhone 订阅链接（Raw HTTPS） |
| --- | --- | --- | ---: | --- |
| **中国法定节假日（含调休）** | `#E53935` 红 | 国务院办公厅 2026–2027 官方连续假期横条（如 `春节(休)`）、节日正日单独标出（如 `除夕`、`春节`）与调休补班（如 `春节(班)`），内置 `X-APPLE-SPECIAL-DAY` 标记（若使用系统自带「中国大陆节假日」可不订阅此项） | 39 | `https://raw.githubusercontent.com/SiYanCart/Calandar/main/calendars/china-holidays.ics` |
| **国内补充日历（苹果去重）** | `#2E7D32` 绿 | 配合系统自带「中国大陆节假日」使用，自动剔除苹果已有的 24 节气与节日，仅补充腊八、小年、龙抬头、中元、数九、三伏、农历初一/十五与教师节/公祭日等纪念日 | 120 | `https://raw.githubusercontent.com/SiYanCart/Calandar/main/calendars/china-observances.ics` |
| **国际节假日（著名节日）** | `#1E88E5` 蓝 | 精选全球及主要国家最著名的代表性国际节日（情人节、复活节、万圣节、感恩节、圣诞节、开斋节、排灯节及美/日/韩/法/德/加/澳/新/港著名国庆与文化节） | 76 | `https://raw.githubusercontent.com/SiYanCart/Calandar/main/calendars/international-holidays.ics` |
| **云南大学校历** | `#8E24AA` 紫 | 2025–2026 春季 & 2026–2027 秋/春学期教学周次（含第19–20周期末考周一标注）、注册/开学、军训/研学、缓考、运动会与寒暑假 | 86 | `https://raw.githubusercontent.com/SiYanCart/Calandar/main/calendars/ynu-calendar.ics` |

> **Safari 一键唤起订阅（`webcal://`）**：将上方任意链接开头的 `https://` 替换为 `webcal://`，在 iPhone Safari 中打开即可直接弹出系统日历订阅窗口：
> - `webcal://raw.githubusercontent.com/SiYanCart/Calandar/main/calendars/china-holidays.ics`
> - `webcal://raw.githubusercontent.com/SiYanCart/Calandar/main/calendars/china-observances.ics`
> - `webcal://raw.githubusercontent.com/SiYanCart/Calandar/main/calendars/international-holidays.ics`
> - `webcal://raw.githubusercontent.com/SiYanCart/Calandar/main/calendars/ynu-calendar.ics`

---

## iPhone 订阅步骤

### 方式一：日历 App 直接添加（最推荐，iOS 17 / 18+）

1. 复制上方任意一个 `https://raw.githubusercontent.com/.../*.ics` 链接。
2. 打开 iPhone **日历** App → 点击底部 **日历** → 左下角 **添加日历** → **添加订阅日历**。
3. 粘贴链接并点击 **订阅**。
4. 重复上述步骤添加其余日历；点击每个日历右侧的 **ⓘ**，可自定义颜色、关闭提醒，或选择是否移除附件/提醒。

### 方式二：通过「设置」添加

1. 打开 **设置 → App → 日历 → 账户 → 添加账户 → 其他 → 添加已订阅的日历**。
2. 在「服务器」栏粘贴 `.ics` 链接，点击 **下一步 → 存储**。

### 方式三：开启 GitHub Pages 一键订阅导航页（可选）

仓库已自动生成移动端适配的订阅首页 [`docs/index.html`](docs/index.html)。如需启用网页版一键点击订阅：
1. 在 GitHub 仓库打开 **Settings → Pages**。
2. **Source** 选择 `Deploy from a branch`，Branch 选择 `main`，目录选择 `/docs`，点击 **Save**。
3. 启用后在 iPhone Safari 访问 `https://siyancart.github.io/Calandar/` 即可一键点击订阅全部 4 个日历。

---

## 日历内容详情

### 1. 中国法定节假日（含调休）

依据国务院办公厅官方通知（`国办发明电〔2025〕7号`、`国办发明电〔2026〕10号`）：

| 节日 | 2026 年放假与调休 | 2027 年放假与调休 |
| --- | --- | --- |
| 元旦 | 1/1–1/3 放假（3天）；**1/4（周日）补班** | 1/1–1/3 放假（3天） |
| 春节 | 2/15–2/23 放假（9天）；**2/14、2/28 补班** | 2/5–2/13 放假（9天）；**1/31、2/14 补班** |
| 清明节 | 4/4–4/6 放假（3天） | 4/3–4/5 放假（3天） |
| 劳动节 | 5/1–5/5 放假（5天）；**5/9（周六）补班** | 5/1–5/5 放假（5天）；**5/8（周六）补班** |
| 端午节 | 6/19–6/21 放假（3天） | 6/9 放假（1天） |
| 中秋节 | 9/25–9/27 放假（3天） | 9/15 放假（1天） |
| 国庆节 | 10/1–10/7 放假（7天）；**9/20、10/10 补班** | 10/1–10/7 放假（7天）；**9/26、10/9 补班** |

### 2. 国内补充日历（`china-observances.ics`，苹果自带去重版）

配合 iPhone 系统自带 **「中国大陆节假日」**（保留原生星星图标与右上角「休 / 班」角标）使用，已在 `data/china_observances.json` 开启 `deduplicate_apple_cn: true`，**自动剔除苹果自带已包含的 24 个节气、元宵/七夕/重阳、妇女/青年/儿童/建党/建军节及正月初一/正月十五/八月十五**，做到零重复：

- **补充传统民俗节日**：腊八节、北方小年、南方小年、破五、龙抬头、上巳节、寒食节、浴佛节、中元节、寒衣节、下元节。
- **数九与三伏**：一九至九九（自冬至起算）、初伏/中伏/末伏/出伏（2026 年三伏 40 天，2027 年三伏 30 天）。
- **农历初一 / 十五**：其余农历朔望节点（已自动避开春节、元宵、中元、中秋、寒衣、下元等节日）。
- **补充国内纪念日**：植树节、消费者权益日、全民国家安全教育日、世界读书日、中国航天日、防灾减灾日/护士节、全国助残日、全国爱眼日、全民健身日、中国医师节、抗战胜利纪念日、教师节、烈士纪念日、中国记者节、全国消防日、国家宪法日、国家公祭日。
- 如需恢复包含完整 24 节气与全部国内节日的独立版，将 `data/china_observances.json` 中的 `deduplicate_apple_cn` 改为 `false` 重新运行脚本即可。

### 3. 国际节假日（`international-holidays.ics`）

仅精选全球最著名、辨识度高的国际及主要国家代表性节日（每年 38 条，不与国内法定假日重复，无零碎补假刷屏）：

- 🌍 **全球 / 欧美著名节日**：情人节、圣帕特里克节、愚人节、耶稣受难日、复活节、世界地球日、母亲节、父亲节、万圣节、黑色星期五、平安夜、圣诞节、节礼日、跨年夜
- 🕌 **世界主要宗教/文化大节**：开斋节、宰牲节、卫塞节、排灯节
- 🇺🇸 **美国**：马丁·路德·金日、总统日、阵亡将士纪念日、独立日、北美劳工节、停战纪念日/退伍军人节、感恩节
- 🇯🇵🇰🇷🇸🇬🇭🇰 **亚洲著名节日**：日本成人日、日韩儿童节、香港回归纪念日、新加坡国庆日、韩国光复节、韩国韩文日
- 🇪🇺🇫🇷🇩🇪🇨🇦🇦🇺 **欧美澳加著名节日**：澳大利亚日、澳新军团日、二战欧洲胜利日、加拿大日、法国国庆日、德国统一日、加拿大感恩节

### 4. 云南大学校历（`ynu-calendar.ics`）

依据云南大学官网发布的《2026–2027学年校历》及 2025–2026 春季学期官方节点整理：

- **2025–2026 春季学期**：2026-01-19 寒假开始 → 2/28–3/1 注册 → 3/2 正式上课（第1–20周）→ 7/20 暑假开始。
- **2026–2027 第一学期（秋季）**：2026-08-26 教职工收假 → 8/27–8/30 缓考/新生报到/老生注册 → 8/31 正式上课（25级研学实践 2 周、26级新生军训 3 周）→ 10/29–10/30 运动会暨秋季校园超越赛 → 2027-01-18 寒假开始。
- **2026–2027 第二学期（春季）**：2027-02-18 教职工收假 → 2/18–2/21 缓考与学生注册 → 2/22 正式上课（25/26级研学实践 2 周）→ 4/16 春季校园超越赛 → 7/12 暑假开始。
- 每周一轻量标注教学周次（第19–20周周一直接标注为 `第19周（期末考）` / `第20周（期末考）`，不占满长段横条），并在备注附带 **呈贡校区 / 东陆校区作息时间表**。

---

## 目录结构与后续维护

```text
├── calendars/                  # 生成的 4 个最终 .ics 订阅文件
├── docs/                       # GitHub Pages 订阅导航页及 .ics 副本
├── data/                       # 结构化 JSON 源数据（修改这里即可更新）
│   ├── china_holidays.json
│   ├── china_observances.json
│   ├── international_holidays.json
│   └── ynu_calendar.json
├── scripts/
│   ├── astronomy.py            # 纯 Python 二十四节气/数九/三伏计算
│   ├── chinese_lunar.py        # 纯 Python 1900–2100 农历转换
│   ├── ics_writer.py           # 严格 RFC 5545 + iOS 日历 ICS 输出
│   ├── fetch_cn_holidays.py    # 自动拉取未来年份中国法定假日安排
│   └── generate_calendars.py   # 一键生成全部 4 个 .ics 与 docs/index.html
├── tests/
│   └── test_calendars.py       # 自动化规范与日期校验测试
└── .github/workflows/
    └── update-calendars.yml    # GitHub Actions 定期自动更新工作流
```

### 本地生成与验证（零第三方依赖，仅需 Python 3.10+）

```bash
python3 scripts/generate_calendars.py
python3 -m unittest discover -s tests -v
```

### 后续年度更新方式

1. **中国法定假日与节气**：GitHub Actions 每月 1 日及每年 11 月 10 日会自动运行，检测到 2028+ 年新公告后会自动同步并提交更新；也可随时编辑 `data/china_holidays.json` 并推送，Action 会自动重新生成 `.ics`。
2. **云南大学校历**：每年夏季云南大学官网发布新学年校历 PDF 后，在 `data/ynu_calendar.json` 的 `semesters` 数组中追加新学期条目并提交，iPhone 日历会在下次自动刷新时同步最新校历。
3. **国际节假日**：在 `data/international_holidays.json` 中追加新年份条目后推送即可自动更新。
