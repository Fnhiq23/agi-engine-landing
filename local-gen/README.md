# 多模态生成器 · 对话 × 生成协同（v6.3 本地轻量生成：文本 + 像素）

> v1：纯本地程序化通道（零外部算力/模型/网络）
> v2：双通道（local 程序化 / semantic 产出 spec）
> v3（`neural_brain.py`）：认知模型 + 神经生图引擎编排层，端到端语义化生图闭环
> v4（`nn_brain.py`）：真实 PyTorch Transformer 神经网络替代规则认知层 + GPU 直调适配层 + 权重落盘
> v5（`neural_chain.py`）：全神经网络链——12 层 `nn.Module`，主体/槽位/引擎路由神经化
> v6（`neural_chain_v6.py`）：全神经化——14 层，把 v5 推理后处理残留的正则/阈值/if-else 也全部改成神经头，推理路径认知决策零规则
> v6.1：图/文/视频全覆盖——新增 `text` 意图与 `TextGen` 引擎 + 4 类文本风格，本机 CPU 端到端重训
> v6.2：文本题材/长度维度 + 前端接入——新增 `GenreNet`（文章/诗/故事/文案/邮件/总结）与 `TextLengthNet`（短/中/长）两个神经头（16 层），`device-cognition.html` 前端同步图/文/视频+题材长度解析
> v6.3（本次）：**本地轻量生成**——大脑认知直接驱动本机真实可训练的文本模型（`local_text_gen.py` 字符级 GPT）与像素模型（`local_pixel_gen.py` 条件卷积解码器），CPU 端到端、权重落盘、零网络零积分

## v6.3 本地轻量生成：文本 + 像素（最新）

由 10 Agent 团队全网论文/GitHub 扫描（2026-12-17）提炼理论并落地。大脑 v6.2 的 cog（题材/风格/主体/长度/意图）作为条件，驱动两个本机可训练、可推理的生成模型——**不是把认知网络改大，而是让它真正接上生成能力**：

| 模型 | 文件 | 架构 | 条件来源 | 产物 |
|---|---|---|---|---|
| 文本 | `local_text_gen.py` | 字符级 GPT-nano（decoder-only Transformer，CTRL 式控制码前缀） | genre/style/subject/length | 题材/风格/长度可控的短文片段 |
| 像素 | `local_pixel_gen.py` | 条件卷积解码器（条件 embedding + 噪声 → 转置卷积 → 32×32 RGB） | style/genre/subject/intent | 随条件变化的图案（风格换色/题材换形/主体换色相） |

本机 CPU 实测（2026-12-17）：文本 3780 样本 / 15 epoch / **126720 参数 / loss 0.189 / 1 分钟**；像素 10080 样本 / 40 epoch / **356515 参数 / loss 0.00163 / 2.5 分钟**（量化为 SDPA 融合注意力 + 向量化训练后，从抢核小时级降到分钟级）。端到端 `chat.py --local-model`：大脑认知（题材/风格/主体/长度）→ 本地生成，文本按题材出诗/信/文、像素按风格换配色，均验证生效。

理论来源（诚实标注）：CharPoet（arXiv:2401.03512，字符级天然解决中文字数控制）、CTRL（arXiv:1909.05858，控制码前缀条件生成）、nanoGPT/minGPT（字符级 GPT 骨架）、TinyGAN（arXiv:2009.13829，监督蒸馏替代对抗博弈）、VQ-VAE/条件解码器（潜向量+条件→像素）。

> **诚实边界（不可删改）**：本机无 GPU（cuda=False/device_count=0），全程 CPU 训练；这两个是**轻量弱监督小模型**——文本仅学到千级模板语料的分布（风格化片段/模板重组，无世界知识、非连贯长文、非 LLM），像素是拟合程序化几何/色块的小型解码器（"赛博朋克猫"只是霓虹形状，非语义文生图、非 SDXL/扩散）。**与上层 ImageGen/TextGen 是互补通道，不是替代**；真高清语义图/高质量长文本仍由上层工具执行，耗积分、须授权。eval loss 仅在自建小样本上成立，不代表通用能力；非 AGI、非"全球最强"。

接入：在 `chat.py` 用 `--local-model` 或说「本地生文 / 本地生图」触发，大脑认知后走本机小模型；上层真语义通道保持不变。

## v6.2 文本题材/长度维度 + 前端接入

本机算力（2026-12-17 实测）：**无 GPU（cuda=False）、5 核 AMD EPYC 9754、8.2GB 内存**，
torch 2.15 CPU 端到端训练；GPU 适配层在有 CUDA/MPS 时自动直调。大脑现在覆盖三类真语义：

| 意图 | 引擎 | 例 |
|---|---|---|
| `images` 图 | `ImageGen` | 「画一只赛博朋克风格的猫，高清」 |
| `video` 视频 | `VideoGen` | 「做一个10秒全息数据流光视频」 |
| `text` 文 | `TextGen` | 「写一篇幽默风格关于猫的文章」「写一首文艺风格关于青春的诗」 |
| `files` 文件 | `LocalProgrammatic` | 「导出csv报告文件」（本地程序化，非真语义） |

文本创作新增 4 类神经风格：`humor` 幽默 / `formal` 正式 / `literary` 文艺 / `concise` 简洁；
`END_VOCAB` 增加文本专用结尾 token（`well-structured and complete`），由 PromptTokenNet 神经输出。

**v6.2 新增两个正交维度**（均由独立 `nn.Module` 头输出，推理 argmax + 查表零规则）：

| 维度 | 神经头 | 类别 |
|---|---|---|
| 题材 genre | `GenreNet` | `none/article/poem/story/copy/email/summary`（文章/诗/故事/文案/邮件/总结） |
| 长度 length | `TextLengthNet` | `none/short/medium/long`（短/中/长） |

`submit_job` 的 TextGen 参数现由神经头直出：`genre`（题材）+ `tone`（风格）+ `length`（长度档），
不再用风格冒充题材、也不再靠 prompt 字符串猜长度。
前端 `device-cognition.html` 已同步：纯本地规则解析（零网络），图/文/视频三类 + 题材/长度字段与神经链认知表示兼容；
诚实边界明示「前端规则解析器 ≠ 后端全神经链，两条独立实现、字段兼容」。

## v6 全神经化（基座）

v5 主干虽全神经，但推理后处理仍残留规则：`re.sub` 标点清洗、`if e<s` 交换、
`style_strength>0.5`/`detail>0.5` 阈值、`quality=="none"` 转换、channel if-else、硬编码 fallback。
v6 把这些**认知决策全部改成神经层输出**，推理时 Python 只做 argmax + dict 查表（detokenize）。

```
NeuralChainV6（14 层 nn.Module）
  TokenStream → ContextEncoder → MaskedPool
    ├ IntentNet / StyleNet / QualityNet / CountNet / SecondsNet
    ├ SubjectPointer  → start + length（恒正，结构上无 e<s 倒挂）
    ├ CharCleanNet    → 逐字符 keep/drop（替代 re.sub 标点清洗）
    └ SlotFusion → cond
         ├ PromptTokenNet → style_desc/detail/end 三类 token（替代阈值+模板拼接）
         ├ ChannelNet     → channel 类别（替代 if-else）
         └ EngineRouter   → engine 类别
```

| v5 残留规则 | v6 神经化 |
|---|---|
| `re.sub` 标点清洗 | CharCleanNet 逐字符 keep/drop 二分类 |
| `if e<s` 交换 | SubjectPointer 输出 start+length（length 恒正） |
| `style_strength>0.5` | PromptTokenNet.style_desc 11 类 token 头 |
| `detail>0.5` | PromptTokenNet.detail 2 类 token 头 |
| prompt 模板拼接 | PromptTokenNet.end + 词表 detokenize |
| `channel` if-else | ChannelNet 神经分类头 |
| `quality=="none"` / fallback | dict 查表（detokenize） |

- **端到端联合训练（本机 CPU，约 19 分钟）**：7844 样本（图 3690 / 文 3348 / 视频 750 / 文件 56）/ 80 epoch / 183765 参数，权重落盘 `neural-chain-v6/neural_chain_v6.pt`。11 个神经头 eval 实测**全部 1.0**（意图/风格/质量/数量/时长/引擎/通道/题材/长度/主体/字符清洗 + prompt 全 1.0，见 `output/neural-chain-v6/train_report.json`）。16 层含新增 GenreNet/TextLengthNet。
- **全量端到端验证**：7844 样本批量实测——意图 1.0、引擎 1.0、题材 1.0、长度 1.0、主体抽取 1.0（7844/7844，五头全满）。三模态对话入口实测：文本「写一篇幽默风格关于猫的文章，简短一点」→ intent=text/TextGen/genre=article/length=short/主体「猫」；「写一首文艺风格关于青春的诗，详细一点」→ genre=poem/length=long；视频「做一个10秒全息数据流光视频」→ VideoGen/10秒；图「画一只水墨风格的猫」→ ImageGen/主体「猫」，均正确。前端 `device-cognition.html` Node 解析实测五类均正确（图/文/视频/文件 + 题材长度）。
- **train/eval 一致性修复**：`ContextEncoder` 不传 `src_key_padding_mask`——PyTorch 2.x 在 eval + bool padding mask 时启用 nested-tensor 原型路径，令 padding 位置表示与 train 不一致，曾使依赖 `h.mean(1)` 的 sub_len 头 train=1.0/eval=0.27。统一走无 mask 路径（padding 靠 PAD 嵌入 + `MaskedPool` 在池化阶段排除）后 train/eval 行为一致，消除虚高假象，history 与 final 均为真实评测。
- **静态规则审计** `--audit`：推理路径 `re_calls=0`；仅 `_decode_subject` 的执行神经 keep 解码掩码含 if/比较，认知决策 0 规则。
- **逐层可核验** `--trace`：14 层全部输出真实张量形状。
- **对话入口已接入**：`chat.py`/`dialog2image.py` 优先 v6（source=`neural_chain_v6`），逐级回退 v5/v4。

诚实边界（不可删改）：
- 本链是**轻量、弱监督**网络：造训练标签时用规则是**蒸馏手段**，推理时零认知规则；
  不是海量数据学到的通用认知，非"全球最强"，不是 AGI/意识。
- 真像素生成仍由上层 ImageGen/VideoGen 执行，真文本创作由上层 TextGen/文本模型执行；
  神经链负责认知/槽位/prompt token/引擎路由，本机无 GPU/无扩散模型/无生成权重，
  不在本地生成像素或长文本。prompt end token "clean composition"/"well-structured" 等是神经选择结果，非承诺画质或文笔。

## v5 全神经网络链

相对 v4 的质变：v4 只有 Transformer + 意图/风格两个头，其余槽位与引擎选择全是正则规则；
v5 把「内部所有层与各引擎」全部做成神经网络，首尾以张量相接，可联合训练、逐层追踪。

```
语义需求 → neural_chain.py → NeuralBrainChain（12 层全 nn.Module）
  层1  TokenStream         字符嵌入 + 位置编码
  层2  ContextEncoder      Transformer 上下文编码
  层3  MaskedPool          掩码均值池化
  层4  IntentNet           意图分类  → images/video/files
  层5  StyleNet            风格分类  → cyberpunk/sci-fi/...
  层6  SubjectTagger       指针网络  → 主体起点/终点（抽取连续片段，非正则）
  层7  QualityNet          质量分类
  层8  CountNet            数量分类
  层9  SecondsNet          时长分类
  层10 SlotFusion          各槽位软分布融合 → cond 条件向量
  层11 PromptComposerNet   prompt 决策（细节/风格强度）
  层12 EngineRouter        引擎路由 → ImageGen/VideoGen/LocalProgrammatic
  → job → 上层执行 → 回写闭环
```

- **端到端联合训练**：2278 样本 / 146914 参数 / 80 epoch；7 个神经头全部 1.0（主体 span 1.0），权重落盘 `neural-chain/neural_chain.pt`。
- **逐层可核验**：`--trace` 打印每层输出张量形状，证明链上每层真实执行、层间以张量传递。
- **主体提取用指针网络**：v4 的字符 BIO 会把"赛博朋克风格的猫"误标成"风猫"；v5 用 span pointer 抽连续片段，输出"猫"，从结构上杜绝跳字/串字。
- **引擎路由也是神经层**：`EngineRouter` 输出走哪个引擎——"各引擎由神经链驱动"落到实处。
- **对话入口已接入**：`chat.py` / `dialog2image.py` 优先用 v5（source=`neural_chain_v5`），不可用回退 v4；本地程序化通道保留。

诚实边界（不可删改）：
- 本链是**轻量级、弱监督**网络：标签由本地规则合成语料蒸馏，不是海量数据学到的通用认知；不是"全球最强"，更不是 AGI/意识。
- 真像素生成仍由上层 ImageGen/VideoGen 执行；神经链负责认知、槽位决策与引擎路由，不在本地生成像素。
- 本机无 GPU（见下表），GPU 直调适配层降级 CPU；`EngineRouter` 选的是"用哪个引擎"，不等于本地能跑生图模型。

## v4 真实神经网络（v5 的前身）

```
语义需求 → nn_brain.py
   ├─ pick_device()  GPU 直调适配：CUDA/MPS 可用即直调，无 GPU 降级 CPU（如实报告）
   ├─ CognitiveNet  真实 Transformer（Embedding + 2×Encoder + pooling + 双分类头）
   │    本地训练 408 样本 / 76814 参数 / 权重落盘 nn-brain/cognitive_net.pt
   │    意图分类(images/video/files) + 风格分类(cyberpunk/sci-fi/...) 均达 100%
   ├─ NN 推理 → 认知表示(含置信度) → submit engine job
   └─ 上层 ImageGen 执行 → --commit 回写 → 闭环 done
```

- **这是真神经网络**：可训练、可推理、`state_dict` 权重落盘（318KB），非规则式槽位解析。
- **GPU 直调适配层**：`--probe` 显示本机 `cuda=false/device_count=0`，降级 CPU；在有 GPU 的机器上自动切 CUDA/MPS 直调。**本机无 GPU，绝不声称用了 GPU。**
- **未采纳"全球最强"**：本机无 GPU/无预训练权重/无 `diffusers`，且"全球最强"无法验证；采用可验证的轻量 Transformer，诚实标注规模。

## GPU 硬件事实（2026-12-17 实测）

| 项 | 实测 |
|---|---|
| nvidia-smi | 不存在 |
| torch.cuda.is_available() | False（torch 2.15.0+cu132） |
| device_count | 0 |
| /dev/dri | 仅 card0 渲染节点，无显卡型号 |
| ROCm/OpenCL/Vulkan | 均无工具 |
| CPU | AMD EPYC 9K65（云沙箱 5 核） |
| 结论 | **GPU 直调本地硬件在本机物理不可行**；适配层代码 GPU-ready，换到有 GPU 的机器即自动启用 |

## v3 端到端闭环（本次新增）

```
用户语义需求
   │
   ▼
neural_brain.py  大脑 v3
   ├─ CognitionModel 认知模型（确定性深度解析，非 LLM/神经网络）
   │    意图/主体/风格/构图/光照/氛围/质量/数量/时长 → 合成英文 prompt
   ├─ NeuralEngine.submit()  →  engine-job-*.json（status=submitted）
   │
   ▼  上层 Agent 调 ImageGen/VideoGen（真模型，耗积分，须授权）
   │
   ▼
neural_brain.py --commit  →  engine-registry.json（status=done）
```

- **认知模型**：把中文语义拆成 9 类槽位 + 风格词英译映射，输出模型友好的 prompt（如 `猫, cyberpunk, close-up, neon glow, ultra detailed, no text`）。主体提取已去除"一只/风格的/的/8k"等助词与画质词。
- **神经引擎**：`submit → 上层执行 → --commit 回写` 三段闭环，job 与登记表落盘可核验，状态机 `submitted → done`。
- **v1/v2 全部保留**：`generate.py`、`chat.py`、`brain.py` 与原有产物不受影响。

## v4 用法（nn_brain.py）

```bash
python3 nn_brain.py --probe                                  # GPU/CPU 硬件探测
python3 nn_brain.py --train --epochs 60                      # 本地训练神经网络 + 权重落盘
python3 nn_brain.py --demo                                   # NN 推理演示（CPU/GPU 自动）
python3 nn_brain.py "画一只赛博朋克风格的猫，高清" --predict   # NN 推理认知表示（含置信度）
python3 nn_brain.py "画一只赛博朋克风格的猫，高清" --job --count 1  # NN 驱动提交生图 job
python3 nn_brain.py --no-gpu --train                         # 强制 CPU 训练
```

## v4 验证记录（2026-12-17）

| 项 | 结果 |
|---|---|
| GPU 探测 | cuda=false / device_count=0 / 降级 CPU（如实） |
| 神经网络训练 | 408 样本 / 76814 参数 / 60 epoch / loss 2.57→0.0014 |
| 分类精度 | 意图 100% / 风格 100%（训练集） |
| 泛化推理 | 科幻(92%)、赛博朋克(99.9%)、video/files 分类正确 |
| 权重落盘 | `cognitive_net.pt` 318KB / 30 个 state_dict 键 |
| v4 端到端闭环 | NN job `20261217-031952-9285` submitted→done，上层真生赛博朋克猫 1536×1024 |
| 无网络调用 | grep 无 requests/urllib/socket/urlopen ✓ |

## 诚实边界（不可删改）

- 项目大脑 `CortexBrain` 本体是**确定性规则编排系统**，不存在可"启用"的本地神经网络权重引擎；本机无 GPU / 无权重 / diffusers 未装。
- v4 的 `CognitiveNet` 是**独立可替换模块**，未改动 app.html 的 `CortexBrain`（确定性可审计资产 + E2E 门禁；替换属架构倒退，故不合并）。
- v4 是**轻量认知分类网络**，不是"全球最强"模型，不是 AGI/意识；训练/推理全本地、零网络。
- **认知模型** = 确定性语义解析 + 槽位合成，不是 LLM / 神经网络推理；不产生"意识"或"权重升级"。
- **神经引擎** = 编排适配层；真语义生图由上层模型工具执行，不在此脚本内硬编码模型调用。
- **local 通道**产物 = 程序化合成，非语义文生图；**engine 通道**产物 = 真·AI 模型生成，需授权、耗积分（图约 5–10 分/张，视频约 50–100 分/5 秒）。

## 用法

```bash
# 编排中枢 v2（自动判通道）
python3 brain.py --demo
python3 brain.py "生成4张程序化分形图"           # → local
python3 brain.py "画一只赛博朋克风格的猫，高清"   # → semantic（产出 spec）
python3 brain.py "做一个10秒全息数据流动画"       # → semantic

# 只看语义 spec / 强制通道
python3 brain.py "画一只猫" --emit-spec
python3 brain.py "做一个10秒视频" --channel local

# v1 组件（保留）
python3 chat.py "生成4张图"
python3 generate.py                              # 全部本地生成
```

## 产物（output/）

| 类别 | 文件 | 来源 |
|---|---|---|
| 程序化文件 ×8 | `report.md` `data.csv` `manifest.json` `config.yaml` `notes.txt` `diagram.svg` `card.html` `report.pdf` | local（零模型） |
| 程序化图 ×4 | `images/01-fractal.png`(960²) `02-waveform` `03-network` `04-gradient` | local（零模型） |
| 程序化视频 ×1 | `showcase-10s.mp4`（640×360/h264/240帧/10.0s） | local（零模型） |
| **语义高清图 ×4** | `semantic/*.png`（**1536×1024**，AI 生成） | **semantic（真模型）** |
| **语义视频 ×1** | `semantic/showcase-semantic-10s.mp4`（1152×768/h264+aac/243帧/**10.125s**） | **semantic（真模型）** |
| 语义请求 spec | `semantic/specs/req-*.json` | brain.py（可核验） |
| **v3 认知生图 ×1** | `engine-run/A_cyberpunk_cat__*.png`（**1536×1024**，赛博朋克猫/霓虹逆光/特写） | **engine（真模型，闭环登记）** |
| 引擎 job / 登记表 | `engine-jobs/engine-job-*.json`、`engine-registry.json` | neural_brain.py（submitted→done） |

## v3 用法（neural_brain.py）

```bash
python3 neural_brain.py --demo                                          # 认知模型 + 引擎能力演示
python3 neural_brain.py "画一只赛博朋克风格的猫，霓虹逆光，特写，高清" --parse  # 看认知表示/prompt
python3 neural_brain.py "画一只赛博朋克风格的猫，霓虹逆光，特写，高清" --job --count 1  # 提交生图 job
python3 neural_brain.py --commit <job_id> <图片路径...>                  # 上层执行后回写登记
python3 neural_brain.py --status                                         # 查看闭环登记表
```

## 验证记录（2026-12-17）

| 项 | 结果 |
|---|---|
| **v3 认知解析** | 9 槽位 + 风格英译正确，subject 去助词（猫/城市/数据流动） |
| **v3 通道判定** | PASS 4/4（engine×2 / local×2） |
| **v3 端到端闭环** | job `20261217-031459-3659` submitted→done，上层 ImageGen 真生 1 张 1536×1024，PIL verify 通过 |
| **v3 状态机** | engine-registry.json 登记 1 条 done，artifacts=1 |

| 项 | 结果 |
|---|---|
| 程序化图 4 张 | PIL verify 全过 |
| 程序化视频 | ffprobe 10.0s / h264 / 240 帧 |
| 语义高清图 4 张 | 1536×1024，PIL verify 全过 |
| 语义视频 | ffprobe 10.125s / h264+aac / 1152×768 |
| 双通道判定 | PASS 4/4 |
| 深度槽位 | 8 字段解析正常 |
| 本地通道 | 委托 generate.py 成功 |

## 环境事实（为何 semantic 走上层模型）

本机 `torch` 无 CUDA、`diffusers` 未装、无任何本地模型权重、无 GPU。真语义生图/视频只能走上层 Agent 的模型工具，或联网下载权重（CPU 极慢）。故 semantic 通道设计为"产出 spec + 上层执行"，不在此脚本内硬编码模型调用。

## 依赖

local 通道：Python 3.11、numpy、Pillow、openpyxl、reportlab、ffmpeg（libopenh264 回退链）。
semantic 通道：上层 Agent 的 ImageGen / VideoGen 工具（需授权）。
neural_chain 通道：Python 3.11、torch 2.15（CPU 即可，有 CUDA/MPS 自动直调）；无网络、无外部权重。

## v5 验证记录（2026-12-17）

| 项 | 结果 |
|---|---|
| 端到端训练 | 2278 样本 / 80 epoch / loss 0.0002 / 146914 参数 |
| 7 个神经头精度 | 意图/风格/质量/数量/时长/引擎/主体span 全部 **1.0**（主体 1.0） |
| 12 层逐层追踪 | `--trace` 全部输出真实张量形状（TokenStream→EngineRouter） |
| 主体提取泛化 | "…赛博朋克风格的猫，霓虹逆光，高清" → `猫`（v4 误标"风猫"已消除） |
| 引擎路由 | 文本→VideoGen、图→ImageGen、文件→LocalProgrammatic（3/3） |
| 对话入口 | chat.py / dialog2image.py 均 source=`neural_chain_v5`，本地通道兼容 |
| 权重落盘 | `output/neural-chain/neural_chain.pt`（含 12 层 state_dict） |
| 零网络调用 | grep 无 requests/urllib/socket/urlopen |

用法：
```
python3.11 neural_chain.py --probe                # 硬件探测
python3.11 neural_chain.py --train --epochs 80     # 端到端训练+落盘
python3.11 neural_chain.py --arch                  # 12 层结构/参数量
python3.11 neural_chain.py "..." --trace           # 逐层张量追踪
python3.11 neural_chain.py "..." --predict         # 全神经认知 JSON
python3.11 neural_chain.py "..." --job             # 神经引擎路由→job
```
