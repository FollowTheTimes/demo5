# 弦光 ONE · 任务指挥中心

发布会筹备智能体。给出一句需求，六个职责节点协同完成原网页查证、场地初选、供应商报价核算、活动流程和交付物。支持途中改预算、替换场地、查看旧版本、下载 Word 与两份 Excel。

![任务指挥中心](docs/mission.png)

## 用 3 分钟走通一次

1. 使用首屏示例指令，点击「解析任务」。核对城市、人数、预算和日期，点击「启动协作」。
2. 打开「调研证据」。点击候选来源，查看原文快照、计价单位和真实网址。
3. 回到「任务编排」输入「改成 300 人，预算 3 万元，不要第一家」。确认差异后重排，切换 V1 与 V2 比较。
4. 在「成果交付」打开费用明细和执行清单。没有可比公开价格的科目保留“待询”，不会按零元报价。

## 真实数据的范围

优先演示上海。应用执行公开搜索和一组可复核的原站直访，每轮实时获取页面。内置的是检索入口和表格解析规则，仓库不打包历史报价。当前解析剧院座型容量、按人茶歇起价和半天摄影参考价。场租、设备、人员、含税价和实际档期仍可能需要向服务商确认。搜索受限或资料不足时只交付部分结果，其他城市覆盖程度由当时可访问的网页决定。

端侧用 React + TypeScript，服务端用 FastAPI、SQLite、异步任务组与 SSE。模型参与需求解析、检索式生成、现场流程与候选审核，财务计算和版本一致性由程序保证。证据图来自隔离浏览器对获取到的 HTML 的只读呈现，会关闭页面脚本及外部资源。原始资料与截图在本机 `.runtime/`，对外只读，不联系商家、不下单。

## 本地运行

需要 Python 3.11+、Node.js 22.18+ 或 24、npm，以及一套兼容 Chat Completions 的模型服务。Windows 可直接双击 `start.cmd`。其他平台在项目根目录执行以下命令。

```sh
python -m venv .venv
# macOS / Linux
source .venv/bin/activate
# Windows PowerShell 改用 .\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
npm ci
npm run build
python run.py
```

浏览器访问 [http://127.0.0.1:8765](http://127.0.0.1:8765)。服务默认仅绑定本机，Ctrl+C 停止。前端改动后需重新构建。开发时也可在后端运行期间执行 `npm run dev`。

### 模型配置

在项目根目录新建被 Git 忽略的 `apikey.txt`，按下列格式填写，值不用引号。也可设置环境变量 `AGENT_API_KEY`、`AGENT_BASE_URL` 和 `AGENT_MODEL`。示例里的密钥为空，需要自行填写。模型请求仅由 Python 后端发出。

```yaml
base-url: https://dashscope.aliyuncs.com/compatible-mode/v1
chat-path: /chat/completions
model-name: qwen4-35b-a3b
api-key:
```

当本地目录名恰为 `A1` 时，应用也能读取上一级目录的同名配置。优先级为环境变量、当前项目文件、上一级文件。服务不对公网提供访问，不要把密钥放进前端或提交历史。真实调用会消耗你的模型额度。

### 验证

```sh
npm test
python -m pytest -q
npm run build
# 以下两项需已运行的服务、联网和有效密钥，会产生真实模型调用
python tests/live.py
npm run e2e
```

Windows 浏览器测试默认使用 Edge。其他系统执行 `npx playwright install chromium`，可用 `BROWSER_CHANNEL` 指定可用渠道。运行状态与测试产物均被 Git 忽略。

若机器没有 Edge 或 Chrome，执行 `python -m playwright install chromium` 以启用服务端证据截图。浏览器不可用时仍可读取网页文字。因代理返回保留地址时，仅固定 HTTPS 入口可按证书校验访问。

[产品需求](PRD.md) · [实测记录](test-reports/验收报告.md) · [下一幕 · 三维发布](https://github.com/FollowTheTimes/demo6)
