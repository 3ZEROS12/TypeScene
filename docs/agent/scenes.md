# 自定义情景剧场指南（Custom Scene Specification）

当用户让你“把某个真实生活片段 / 校园冲突 / 职场英语场景做成一幕多分支剧场”时，将剧本写入 **`custom_scenes.json`** 即可免重新编译热生效，且不会被后续软件升级覆盖。

---

## 1. 文件位置与协作模式

| 用途 | 源码仓路径 | 绿色便携版路径 | 说明 |
| :--- | :--- | :--- | :--- |
| **个人定制（默认推荐）** | `public/dicts/en/scenes/custom_scenes.json` | `app/dicts/en/scenes/custom_scenes.json` | 独立数组文件，前端优先合并到列表最前；支持同 `id` 覆盖内置场景 |
| **官方 PR 投稿（仅源码仓）** | `scripts/scene_data/*.py` + `campus_scenes.json` | 不适用 | 供开源仓库维护者生成内置剧本，需运行 `python scripts/build-campus-scenes.py --verify` |

---

## 2. 情景设计质量准则（照着写更好玩、更实用）

1. **对话深度**：建议设计 **3–5 轮交互**（不要两句就草草结束）；开局前可配置 1–2 个随机变量 `traits`（改变初始火药味/主动权或决定特殊结局）。
2. **四档情绪语气**：每轮提供 2–4 个不同语气的英文回复，对应固定枚举：
   - `calm`（冷静克制，tag `"零粗口·通用"`）
   - `sarcastic`（阴阳反讽，tag `"无脏字·带刺"`）
   - `firm`（硬气轻躁，tag `"轻躁·非脏话"`）
   - `profane`（暴躁粗口，tag `"强粗口·慎用"`）
3. **结局真实不强行团圆**：结局 `badge` 支持 `win`（体面拿下）、`pyrrhic`（代价惨胜）、`standoff`（僵局止损）、`bitter`（憋屈无解）、`backfire`（情绪反噬）。并非每件事都能讨回公道，遇到“无完美解”场景可设 `hasNoGoodEnding: true`。
4. **必带双译与可泛化公式卡片**：
   - 对方台词加 `npcLiteralCn`、玩家选项加 `literalCn`，对比「地道意译 vs 字面直译」。
   - 每个选项的 `tips` 数组里提供表达拆解：`expr`、`chinglish`（常见中式错译）、`note`、`transfer`（同类场景迁移）、**`pattern`**（可泛化句式骨架，如 `Forget + [借口], explain + [核心问题]`）、`patternMeaning` 与 2 条 `swaps` 换词套用。

---

## 3. 最小可玩 JSON 模板（2 轮示例，可直接写入 `custom_scenes.json`）

```json
[
  {
    "id": "custom_library_seat_2026",
    "author": "你的名字",
    "category": "campus",
    "categoryLabel": "校园日常",
    "title": "图书馆占位被端走",
    "location": "综合楼三楼自习区",
    "hook": "去接杯水回来，东西被挪到角落，对方戴着耳机占了你的插座位。",
    "difficulty": "4 档语气 · 3 种结局",
    "tags": ["占座", "校园冲突", "边界感"],
    "initialTension": 30,
    "initialLeverage": 50,
    "minTurns": 2,
    "maxTurns": 2,
    "hasNoGoodEnding": false,
    "endingsCount": 3,
    "startNodeId": "turn1",
    "traits": [
      {
        "id": "timer_proof",
        "label": "桌上有预约牌",
        "hint": "座位二维码记录还在有效期内，占理筹码 +15。",
        "tensionOffset": 0,
        "leverageOffset": 15
      }
    ],
    "endings": {
      "end_win": {
        "id": "end_win",
        "code": "END A",
        "title": "拿回座位 · 体面收场",
        "badge": "win",
        "badgeLabel": "体面拿下",
        "stage": "结局",
        "summary": "你用简洁的规则事实让对方无话可说，对方收起电脑让出座位。"
      },
      "end_standoff": {
        "id": "end_standoff",
        "code": "END B",
        "title": "冷脸僵持 · 换座止损",
        "badge": "standoff",
        "badgeLabel": "僵局止损",
        "stage": "结局",
        "summary": "对方装傻不认，继续耗着反而耽误复习，你拿着东西直接叫管理员处理。"
      },
      "end_backfire": {
        "id": "end_backfire",
        "code": "END C",
        "title": "音量失控 · 双双被请出",
        "badge": "backfire",
        "badgeLabel": "情绪反噬",
        "stage": "结局",
        "summary": "在静音区爆粗口引来巡馆老师，哪怕你原本占理也一起吃批评。"
      }
    },
    "nodes": {
      "turn1": {
        "id": "turn1",
        "stage": "第 1 轮 / 共 2 轮 · 开场交涉",
        "speaker": "占座同学",
        "npcText": "Oh, nobody was sitting here when I came over.",
        "npcCn": "哦，我过来的时候这儿没人啊。",
        "npcLiteralCn": "哦，我过来时这里没有人在坐着。",
        "choices": [
          {
            "id": "t1_calm",
            "tone": "calm",
            "toneLabel": "冷静克制",
            "registerTag": "零粗口·通用",
            "text": "I stepped out for water—this spot is booked under my ID.",
            "cn": "我只是出去接个水，这个座位是我账号约好的。",
            "literalCn": "我出去拿水了——这个位置登记在我的证件号下面。",
            "next": "turn2",
            "tensionDelta": 5,
            "leverageDelta": 15,
            "tips": [
              {
                "expr": "booked under my ID",
                "chinglish": "this is my reserved seat",
                "note": "比 dry 的 my seat 更强调“系统可查、有凭有据”。",
                "transfer": "酒店登记、快递代收、设备借用核对都能直接套用。",
                "pattern": "[某物/位置] is booked under + [账号/姓名]",
                "patternMeaning": "明确告知某资源已实名登记在自己名下，语气克制但有凭证感。",
                "swaps": [
                  { "en": "The study room is booked under my student ID.", "cn": "研讨室是我用学号预约的。" },
                  { "en": "The package is listed under my phone number.", "cn": "快递登记在我的手机号名下。" }
                ]
              }
            ]
          },
          {
            "id": "t1_firm",
            "tone": "firm",
            "toneLabel": "硬气轻躁",
            "registerTag": "轻躁·非脏话",
            "text": "My laptop and bottle were right on the desk. Please move.",
            "cn": "我电脑和水杯刚才就放桌上呢，麻烦让一下。",
            "literalCn": "我的笔记本和水瓶就在桌子上。请挪开。",
            "next": "turn2",
            "tensionDelta": 20,
            "leverageDelta": 10,
            "tips": [
              {
                "expr": "Please move.",
                "chinglish": "You leave my seat now",
                "note": "先摆事实再短促收尾 Please move，直接亮出边界。",
                "transfer": "电梯门口堵路、健身器械被强占时短句直给。",
                "pattern": "[事实陈述]. Please + [明确动作].",
                "patternMeaning": "不留废话地摆出事实后直接下明确要求。",
                "swaps": [
                  { "en": "I am next in line. Please step back.", "cn": "下一个是我排队，麻烦往后站一点。" },
                  { "en": "The timer is up. Please clear the desk.", "cn": "时间到了，请把桌子腾出来。" }
                ]
              }
            ]
          }
        ]
      },
      "turn2": {
        "id": "turn2",
        "stage": "第 2 轮 / 共 2 轮 · 最后表态",
        "speaker": "占座同学",
        "npcText": "Fine, I just needed an outlet for ten minutes anyway.",
        "npcCn": "行行行，我也就用个插座十分钟而已。",
        "npcLiteralCn": "好吧，反正我只是需要一个插座十分钟。",
        "choices": [
          {
            "id": "t2_calm",
            "tone": "calm",
            "toneLabel": "冷静克制",
            "registerTag": "零粗口·通用",
            "text": "There is a spare outlet behind that pillar. I need my desk back.",
            "cn": "柱子后面还有空插座，我这边要继续用了。",
            "literalCn": "那根柱子后面有一个多余插座。我需要把我的桌子拿回来。",
            "next": "end_check",
            "tensionDelta": -10,
            "leverageDelta": 15,
            "tips": [
              {
                "expr": "need my desk back",
                "chinglish": "give back to me my desk",
                "note": "need X back 是口语高频要回物品/位置的自然表达。",
                "transfer": "借出去的充电宝、被拿走的椅子都能用 need ... back。",
                "pattern": "I need + [所有物/位置] + back.",
                "patternMeaning": "不卑不亢表达“东西我要收回来自己用了”。",
                "swaps": [
                  { "en": "I need my charger back before class.", "cn": "上课前我得把充电器拿回来。" },
                  { "en": "I need my notes back by tonight.", "cn": "今晚之前我需要把笔记拿回来。" }
                ]
              }
            ]
          },
          {
            "id": "t2_profane",
            "tone": "profane",
            "toneLabel": "暴躁粗口",
            "registerTag": "强粗口·慎用",
            "text": "Not my fucking problem. Pack your stuff now.",
            "cn": "少拿插座当借口，关我屁事，现在把东西收拾走。",
            "literalCn": "不是我他妈的问题。现在打包你的东西。",
            "next": "end_check",
            "tensionDelta": 45,
            "leverageDelta": -20,
            "tips": [
              {
                "expr": "Not my fucking problem.",
                "chinglish": "This is not my business",
                "note": "极高火药味强硬拒绝，在安静公共场所极易触发负向结局（降级写法：Not my problem / That is on you）。",
                "transfer": "遇到死皮赖脸甩锅的人时用来彻底划清责任界限。",
                "pattern": "Not my (fucking) problem / That is on you.",
                "patternMeaning": "彻底拒绝为对方的麻烦或失误兜底。",
                "swaps": [
                  { "en": "You missed the deadline—that is on you.", "cn": "是你自己错过截止时间，这锅你自己背。" },
                  { "en": "Forget the excuse, pack your things now.", "cn": "别找借口了，现在把东西收走。" }
                ]
              }
            ]
          }
        ]
      },
      "end_check": {
        "id": "end_check",
        "stage": "结算",
        "outcomeRules": [
          {
            "endingId": "end_backfire",
            "minProfane": 1,
            "reason": "你在安静自习区动了强粗口，情绪爆发反而招来管理员介入。"
          },
          {
            "endingId": "end_win",
            "minLeverage": 65,
            "maxTension": 50,
            "reason": "你用事实凭证加上克制但清晰的边界，体面拿回座位。"
          },
          {
            "endingId": "end_standoff",
            "reason": "双方各自憋着一肚子火，最后你决定不再浪费复习时间。"
          }
        ]
      }
    }
  }
]
```

**图结构铁律：**
- `nodes[startNodeId]` 必须存在。
- 每个选项 `choice.next` 必须指向存在的节点，且**绝对不能形成闭环（死循环）**。
- 终结节点必须配置 `outcomeRules`（末尾建议附一条无条件兜底规则）或直接写 `ending`，且所有 `endingId` 必须在 `scene.endings` 中定义。

---

## 4. 校验与生效

```bash
node scripts/validate-custom.mjs --only scenes
# 或便携版：
node validate-custom.mjs --only scenes
```

校验 `PASS` 后刷新页面进入 **情景实战**，新建场景会自动挂在列表最前方并带有「自建」标签。
