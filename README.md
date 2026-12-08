# 賽車設計模擬遊戲

在瀏覽器裡設計一台不受 FIA 規範限制的賽車，再用物理模擬測試它跑得多快、撐不撐得住。

引擎、空力套件、底盤、輪胎、煞車、冷卻、配重與塗裝都可以自己決定；限制只有預算和物理。

> 本專案是遊戲，與 F1、FIA 或任何車隊無關。物理模型經過簡化，數值不能當作工程依據。

## 功能

- **零件設計**：六個分類的參數，每一項都能展開說明，了解調高調低的影響。
- **預算限制**：總預算 1300，超出就不能測試。
- **即時預估**：改一個值，馬上看到圈速快了或慢了幾秒、哪些項目變好、哪些變差。
- **3D 車體與塗裝**：外形隨設計改變，可換顏色、圖案與車號。
- **單圈回放**：俯視賽道、即時讀數、速度、檔位與溫度圖表。
- **跑動紀錄與幽靈車**：儲存每次單圈，比較設定與成績的差異，最多 3 筆一起跑。
- **三條賽道**：分別偏向低、中、高下壓力。

## 快速開始

需要 [Python](https://www.python.org/) 3.11 以上與 [Node.js](https://nodejs.org/)（開發時使用 22.14）。

- Windows：雙擊 `start.bat`。
- 其他系統（未實測）：`python start.py`。

第一次執行會安裝套件，需要網路。完成後自動開啟 <http://localhost:5173>。按 Ctrl+C 或關掉視窗結束。

加上 `--no-browser` 可以不自動開瀏覽器。若 8000 或 5173 連接埠已被占用，程式不會啟動。

## 怎麼玩

1. 在零件分頁調整設計，看右側的預算與即時預估。
2. 按「跑單圈」做完整模擬並觀看回放（一倍速）。
3. 按「儲存這次紀錄」。
4. 改設計後，勾選想比較的紀錄，再跑一次，它們會以幽靈車一起跑。

想長期保存設計：在「車庫」建立玩家後存車，或用「匯出目前設定」存成 JSON 檔。

遊戲沒有登入機制。跑動紀錄存在瀏覽器裡，換瀏覽器或清除網站資料就會消失。

## 開發

### 安裝

Windows PowerShell，在專案根目錄：

```powershell
cd backend
python -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
cd ..\frontend
npm.cmd install
cd ..
```

macOS 或 Linux 把 `.venv\Scripts\python.exe` 換成 `.venv/bin/python`，`npm.cmd` 換成 `npm`。

根目錄的 `requirements.txt` 只含執行用套件；測試套件在 `backend/requirements-dev.txt`。

### 指令

需要 GNU Make（Windows 上也可用 `mingw32-make`）。

| 指令 | 作用 |
|---|---|
| `make dev` | 啟動後端（含自動重載）與前端 |
| `make test` | 跑後端與前端測試（物理模擬測試較久） |
| `make test-be` | 只跑 pytest，含覆蓋率 |
| `make test-fe` | 只跑 Vitest |
| `make gen-types` | 由後端 OpenAPI 產生前端型別 |

前端型別檢查與打包：在 `frontend/` 執行 `npm run build`。

### 結構

| 路徑 | 內容 |
|---|---|
| `backend/app/sim/` | 物理核心，純函式、結果可重現 |
| `backend/app/api/`、`services/`、`db/` | FastAPI 端點、模擬快取、SQLite |
| `frontend/src/designer/` | 設計器邏輯 |
| `frontend/src/playback/` | 回放、圖表與跑動紀錄 |
| `frontend/src/render3d/` | 3D 車體（Three.js） |
| `frontend/src/ui/` | Preact 元件 |
| `shared/` | 前後端共用的 schema 與範例資料 |

技術：Python、FastAPI、Pydantic v2、SQLite；TypeScript、Preact、Vite、Three.js。

### 文件

- [資料契約](docs/contract.md)：資料模型、驗證規則與 API 錯誤格式。
- [物理模型](docs/physics.md)：公式、出處與檢驗範圍。
- [設計決定](docs/decisions/)：各階段的提案與取捨。
- [變更紀錄](changelog.md)
- [待做的點子](docs/ideas.md)

## 模擬的範圍與限制

校準值標明來源：公開資料、估計或遊戲設定，見 `backend/app/db/calibration_seed.py`。

目前已知的限制：

- 圈速不含換胎時間，所以軟胎的單圈總是最快。
- 避震阻尼可以調整，但不影響模擬結果。
- 迎風面積縮小沒有任何代價。
- 齒比不開放調整，換檔視為理想。
- 參數說明的數字是以範例車在中下壓力賽道量得，其他設計可能不同。
- 嚴重受損的車，單圈模擬可能要數十秒。
- 回放是俯視圖，沒有 3D 回放。
