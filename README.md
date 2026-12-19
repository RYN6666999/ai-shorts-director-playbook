# AI Shorts Director Playbook

> **零字幕也能看懂的全球爆款 AI 短影音實戰手冊：我們踩過的 6 個真實大坑、5 階段自動化製片流程，與可直接複用的分鏡規格／母帶腳本。**

生成漂亮的 AI 畫面已經不難，難的是讓 10–15 秒的直式短片具備真正的**起承轉合、精準卡點音場、物理轉場與無縫重播體感**。這個公開 Repo 整理了我們用低成本雲端 GPU（Colab L4）搭配自動化剪輯管線實測多輪後的失敗復盤與可複用工程規範。

---

## 核心理念：為什麼我們砍掉所有字幕與字卡？

1. **吃下全球無語言門檻流量**：靠中文字幕硬補劇情，等於把流量鎖死在單一語系；改用**道具因果（空碗 → 唯一一顆乾飼料 → 豪華炒飯山）＋第二角色互動＋身體微動作**，美、歐、日、韓、台觀眾關靜音也能 1 秒看懂。
2. **重播即流量**：YouTube Shorts 自 2025 年 3 月底起將每一次重播計入觀看次數；像素級首尾閉環或強烈反轉結尾（Peak-End 分離）能直接拉高完播與重播率。
3. **極低單片算力成本**：在 Colab L4 上跑 2 張定妝鎖臉圖＋2–3 段 480P 直式鏡頭，實測僅消耗約 **`0.42–0.55 CU`**，搭配 `--stop-after` 完工自動關機，絕不空燒 GPU。

---

## 五階段可複用製片管線（5-Stage Pipeline）

```mermaid
flowchart LR
    S0["Stage 0: Dramaturgy Gate\n五要素公式 + 零字幕盲測"] --> S1["Stage 1: Anchor Lock\n主角鎖臉 + 關鍵道具定妝"]
    S1 --> S2["Stage 2: Frames Morph\n首尾幀物理轉場 + 自動關機"]
    S2 --> S3["Stage 3: 3-Layer Audio Arc\n真實 BGM 對拍 + ENV + 母帶"]
    S3 --> S4["Stage 4: Visual Seam Audit\n3x3 接縫抽幀 + ebur128 驗收"]
```

---

## 我們踩過的 6 個真實大坑與根治解法

| # | 踩坑項目 | 翻車現象與根因 | 可複用的根治解法 |
| :--- | :--- | :--- | :--- |
| **1** | **用程式合成 WAV 當 BGM** | Python 合成的鼓點與和弦缺乏真實動態與空間殘響，廉價感極重（`adu-motion-video` 也在 v3.12.0 正式禁用合成音軌）。 | 全面改用原創 AI 音樂（如 Lyria 生成免版權曲）或授權真實音軌，搭配卡點公式精準裁切對拍。 |
| **2** | **用 0.18 秒硬閃白接切片** | 5 幀白屏把兩個無關場景硬切在一起，缺乏「預備 → 主動作 → 落定」動作譜，體感突兀。 | 生片階段直接用 `mode: "frames"` 首尾幀硬鎖，讓 AI 算出火焰席捲、白煙消散等**物理轉場**；剪輯端僅做 `0.12s` 同錨點微縫合。 |
| **3** | **只有兩種狀態、靠字幕硬救** | 「可愛貓 → 廚神貓」只是反差狀態而非劇情；補字幕雖能看懂，卻瞬間喪失全球無語言門檻優勢。 | 引入**因果道具**與**第二角色衝突**，強制通過「關靜音＋零文字盲測」才准進生片階段。 |
| **4** | **在 480P 硬塞兩隻主角互動** | 單一角色張力弱，但同時塞兩隻相似動物或兩張人臉，在 480P 擴散生成下極易互相串臉穿幫。 | 第二角色採**「只露手不露臉」**（例如主人的手從右上方敷衍丟進一顆乾飼料、結尾伸手偷吃被拍開），戲劇張力翻倍且零臉崩風險。 |
| **5** | **只看 `ffmpeg exit 0` 就交片** | 程式沒報錯不代表切點沒黑幀、不代表聲音沒爆音或原片擬音沒被 BGM 蓋死。 | 強制輸出 **3×3 連續接縫抽幀圖**（`audit_seams.jpg`）目視驗收，並以 `ebur128` 實測綜合響度與 True Peak。 |
| **6** | **雲端 GPU 跑完忘關機** | 長批次生片需 8–12 分鐘，人工切視窗查進度容易忘記釋放 GPU，白白空燒算力。 | 所有批次腳本強制掛載 `--stop-after` 完工自動釋放 GPU，並將進度寫入本機狀態檔供 HUD 監控。 |

---

## 可直接套用的 4 大核心技巧

### 1. 零字幕劇作法（借鏡 `smixs/visual-skills`）
- **五要素場景公式**：寫 Prompt 前先用一句話寫死 `Desire（慾望）+ Obstacle（阻礙）+ Geometry（空間幾何）+ Gaze（視線誘導）+ Rhythm（節奏）`。
- **三細節法則（禁用懶惰形容詞）**：禁止寫 `sad / angry / cinematic / epic`。改寫成具體物理事實：
  - **環境壓迫**：刺眼晨光反照空碗、濃白鍋氣衝向鏡頭
  - **身體微動作**：雙耳瞬間往兩側垂塌、鬍鬚下垂、瞳孔收緊、白爪拍開手
  - **聲音錨點**：單顆飼料掉進空瓷碗的孤單「叮—咚」、清脆巴掌聲
- **Peak-End 分離**：高潮（Peak，夜市爆火顛鍋）與離場記憶點（Final Image，霸氣拍開偷吃的手並推回那一顆乾飼料）必須分屬不同鏡頭。

### 2. 真實音軌卡點公式與三層音景（借鏡 `adu-motion-video`）
對拍偏移量公式：
```text
BGM_offset = 起鼓爆點秒數 - 第一個大切點秒數
```
- **Layer 1（原片擬音 Diegetic）**：保留原片空碗敲擊、爆火炒鍋、吃飯聲，並在反轉結局推升至 `0.95x`。
- **Layer 2（卡點音效 Hit SFX）**：可用 `adudir-open/sfx_recommender.py` 零 LLM 毫秒級匹配本機 SFX 庫（`clink → riser → punch+sub → whoosh → slap+pop`）。
- **Layer 3（動態 ENV BGM）**：起（`0.35x`）→ 承（`0.65x`）→ 轉高潮爆點（`1.15x → 0.92x`）→ **合反轉瞬間斷崖收小（`0.22x`）** 讓喜劇拍手聲浮出！
- **統一母帶鏈**：SFX `highpass=f=60` → 總線 `alimiter=limit=0.92:level=false` → `loudnorm=I=-15.5:TP=-1.2:LRA=9` @ 48kHz → `ebur128` 驗收（True Peak `≤ -1.0 dBFS`）。

### 3. 交片前必過 4 道自檢閘門
1. **Non-progressive 檢查**：每一幕結尾主角狀態或觀眾情緒必須真的改變。
2. **10 秒靜音盲測**：關靜音看一遍，確認無字無聲也能一眼看懂因果與笑點。
3. **3×3 連續接縫抽幀圖**：檢查所有切點前後影格無黑幀、無閃跳、無殘影。
4. **`ebur128` 響度驗收**：綜合響度 `-15.5 ± 1.0 LUFS`，True Peak `≤ -1.0 dBFS`。

---

## AI 的美感（AI Aesthetics）

除了短影音製片，我們也把「如何治好 AI 網頁的廉價文字牆、做出競品級互動視覺」的真實踩坑與方法論歸檔於此：

- **[AI 的美感：從「AI 味文字牆」到「競品級互動視覺頁」的實戰復盤](docs/ai-aesthetics/WEB_DESIGN_BENCHMARK_PLAYBOOK.md)**
  - 拆解 4 大 AI 醜網頁病灶（假改皮、文字牆、繁中負字距窒息感、靜態死圖）
  - 整理對標 **E2B / Browserbase / Linear / Cursor** 可直接截取複製的互動元件清單（實機終端沙盒、6 格微型 UI Bento、相容性跑馬燈、里程表數據帶、滑鼠追蹤微光）
  - 附上 6 道可直接貼給 AI Agent 的網頁美感驗收閘門（80%+ 視覺佔比、繁中正字距、Anti-Slop 底線、GPU 動態紀律）

---

## 目錄結構與快速上手

```text
.
├── README.md                                            # 本手冊
├── docs/
│   ├── SPEC_ZERO_TEXT_SHORT.md                          # 完整四幕無字幕分鏡規格書（《一顆乾飼料的復仇》）
│   └── ai-aesthetics/
│       └── WEB_DESIGN_BENCHMARK_PLAYBOOK.md             # AI 的美感：競品對標與去 AI 味網頁實戰復盤
├── examples/
│   └── revenge_kibble_manifest.json                     # 首尾幀鎖臉 + 「只露手不露臉」生片 Manifest 範本
├── scripts/
│   └── assemble_silent_short.py                         # 三層音景母帶合片 + 3x3 接縫抽幀自檢腳本
└── LICENSE                                              # MIT License
```

### 執行合片與自檢腳本

需要本機安裝 `python3` 與 `ffmpeg` / `ffprobe`：

```bash
python3 scripts/assemble_silent_short.py \
  --shot1 path/to/shot1_disrespect.mp4 \
  --shot2 path/to/shot2_snap_transform.mp4 \
  --shot3 path/to/shot3_wok_climax.mp4 \
  --shot4 path/to/shot4_revenge_payoff.mp4 \
  --bgm path/to/your_real_bgm.mp3 \
  --drop-sec 5.5 \
  --sfx-dir path/to/sfx_library \
  --out-dir ./output
```

輸出包含：
- `silent_short_master.mp4`（`1080×1920`, `30fps`, `CRF 16`, `-15.5 LUFS` 母帶成片）
- `silent_short_master_2x_loop.mp4`（雙倍循環檢視版）
- `audit_seams.jpg`（3×3 接縫與情緒節點抽幀檢查表）

---

## 推薦開源生態參考庫

| 開源專案 | 所屬階段 | 最值得直接取用的模組與心法 |
| :--- | :--- | :--- |
| [smixs/visual-skills](https://github.com/smixs/visual-skills) | Stage 0 劇作與留存 | `dramaturgy.md` 五要素公式、三細節法則、Walter Murch 六大法則與 `retention.md` |
| [jijiutong/ai-visual-director](https://github.com/jijiutong/ai-visual-director) | Stage 1 角色與情緒 | 角色一致鎖定、情緒曲線、表情肢體庫與 12 項品管系統 |
| [62656456/ai-film-skills](https://github.com/62656456/ai-film-skills) | Stage 1 模組化製片 | 21 個獨立 AI 電影技能模組與分鏡鏈架構 |
| [aicontentskills/ai-video-storyboard-skill](https://github.com/aicontentskills/ai-video-storyboard-skill) | Stage 1 短影音分鏡 | 15–60 秒短影音多鏡計畫，每鏡附敘事理由與後製清單 |
| [adunext/adu-motion-video](https://github.com/adunext/adu-motion-video) | Stage 3–4 剪輯母帶 | 真實音軌卡點公式、動態 ENV 母帶鏈與 `stills` 連續抽幀規範 |
| [adunext/adudir-open](https://github.com/adunext/adudir-open) | Stage 3 零 LLM 音效 | `sfx_recommender.py` 等 5 支純 Python 演算法，毫秒級配對音效 |
| [adunext/mep](https://github.com/adunext/mep) | Stage 4 視覺自檢 | Motion Edit Protocol 文件制協議與 `request-look.json` 驗片機制 |

## License

MIT
