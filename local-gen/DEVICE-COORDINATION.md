# 设备协同架构与部署

> 一句话定位：设备本地做语义认知解析、云端做神经网络精化与编排、上层模型工具执行真生图——三层各司其职，诚实标注能力边界。

本文档描述 `local-gen/` 中"对话语义化生成真实高清图"的真实落地链路。所有结论以本机 2026-12-17 实测为准，不夸大、不虚构。

---

## 1. 三层架构数据流

```
[用户手机 / PC 浏览器]
   │  对话文本（自然语言）
   ▼
┌─────────────────────────────────────────────┐
│ 层1 设备本地认知层  device-cognition.html     │
│   纯前端 · 浏览器本地语义解析 · 零网络零上传   │
│   → 产出 job spec（仅结构化语义）              │
└─────────────────────────────────────────────┘
   │  job spec（语义字段，不含隐私正文）
   ▼
┌─────────────────────────────────────────────┐
│ 层2 云端编排层                                │
│   neural_chain_v6.py v6.2 全神经化(16层)★★     │
│     图/文/视频全覆盖 + 文本题材/长度神经头      │
│     images/video/text/files · genre/length      │
│   neural_chain.py  v5 全神经链(12层,回退)       │
│   nn_brain.py      v4 Transformer(回退)         │
│   neural_brain.py  v3 job 闭环登记              │
│   dialog2image.py / chat.py 统一/对话入口       │
│   → 全神经认知+prompt token+引擎路由→job        │
└─────────────────────────────────────────────┘
   │  engine-job-*.json（status=submitted）
   ▼
┌─────────────────────────────────────────────┐
│ 层3a 本地轻量生成层（v6.3 新增，CPU/零积分）  │
│   local_text_gen.py 字符级GPT → 短文片段      │
│   local_pixel_gen.py 条件解码器 → 32×32 图案  │
│   由大脑 cog 条件化 · --local-model 触发      │
│   质量有限 · 与上层互补非替代                 │
├─────────────────────────────────────────────┤
│ 层3b 上层模型执行层  上层 Agent 工具          │
│   ImageGen 真图 / VideoGen 真视频 /            │
│   TextGen 真文本创作 · 消耗积分 · 须授权       │
│   → --commit 回写 → status=done               │
└─────────────────────────────────────────────┘
   │
   ▼
本地短文/32×32 图案 或 真图 1536×1024 / 真视频 / 文本
```

## 2. 每层职责

| 层 | 组件 | 做什么 | 不做什么 |
|---|---|---|---|
| 设备本地认知 | `device-cognition.html` | 浏览器本地语义解析，产出 job spec | 不上传用户正文、不跑真生图、不连模型服务 |
| 云端编排 | `neural_chain_v6.py` v6.2 / `neural_chain.py` v5 / `nn_brain.py` v4(回退) / `neural_brain.py` / `dialog2image.py` / `chat.py` / `device-cognition.html`(前端) | 16 层全神经链：认知+槽位+prompt token+引擎路由+文本题材/长度头，推理零认知规则；图/文/视频三类全覆盖，对话入口优先 v6，前端纯本地规则解析零网络 | 不远程调度设备算力、不在脚本内硬编码生图模型 |

> **对话模块真语义视频（2026-12-17）**：`chat.py` v2 已接入大脑模型——带语义线索的图/视频需求（如"做一个10秒赛博朋克全息数据流光视频"）经 `nn_brain` 认知后产出 `VideoGen` job，上层 Agent 执行真视频、再 `--done` 回写闭环；程序化/文件需求仍走 v1 本地通道（免费）。修复了"数据流光"被文件规则裸"数据"误判的路由 bug，路由判定 4/4。诚实边界：v1 的"10秒视频"是本地动态图形，非真语义视频。
| 本地轻量生成（v6.3） | `local_text_gen.py` / `local_pixel_gen.py` | 大脑 cog 条件化驱动本机 CPU 小模型：字符级 GPT 产短文片段、条件解码器产 32×32 图案；零网络零积分、`--local-model` 触发 | 非 LLM/非语义文生图、文笔画质有限、与上层互补非替代 |
| 模型执行 | 上层 Agent `ImageGen`/`VideoGen`/`TextGen` | 真模型生成 1536×1024 高清图 / 真视频 / 真文本创作、耗积分、授权后执行 | 不做语义解析、不保证无限免费、不在本机无 GPU 时本地推理 |

## 3. 设备能力边界（诚实）

| 边界 | 说明 |
|---|---|
| 无法远程调动设备 GPU/CPU | 云端 Agent 不能远程调用用户手机的算力；设备不被当作远程计算节点 |
| 设备承担本地认知解析 | 设备层只在本地浏览器把对话解析为结构化语义 spec，零网络零上传 |
| 真生图靠上层模型 | 像素级图像由上层 `ImageGen`/`VideoGen` 工具生成，消耗积分且须授权 |
| GPU 直调本机不可行 | 本机物理无 GPU（见第 5 节）；`pick_device` 仅在有 GPU 的机器自动启用 CUDA/MPS |

## 4. 硬件事实（2026-12-17 实测）

| 项 | 实测值 |
|---|---|
| `nvidia-smi` | 不存在 |
| `torch.cuda.is_available()` | `False`（torch 2.15.0+cu132） |
| `torch.cuda.device_count()` | `0` |
| MPS | `False` |
| `/dev/dri` | 仅 `card0` 渲染节点，无显卡型号 |
| ROCm / OpenCL / Vulkan | 均无工具 |
| CPU | AMD EPYC 9K65（云沙箱 5 核） |
| 结论 | **GPU 直调本机物理不可行**；`pick_device` 适配层 GPU-ready，换到有 GPU 机器即自动启用 |

## 5. 端到端流程（5 步）

| 步 | 环节 | 产物 |
|---|---|---|
| 1 | 用户对话：输入"画一只赛博朋克风格的猫，高清" | 中文自然语言 |
| 2 | 设备本地解析：`device-cognition.html` 本地跑语义解析 | job spec（语义字段） |
| 3 | 云端全神经化：`neural_chain_v6.py` v6 走 14 层神经链，认知+槽位+prompt token+ChannelNet/EngineRouter 路由，推理零认知规则 | cognition（intent/style/subject/prompt_tokens/engine/channel） |
| 4 | 提交 job：合成英文 prompt，写 `engine-job-*.json` | `status=submitted` |
| 5 | 上层 `ImageGen` 真生图 + `--commit` 回写 | 1536×1024 图，`status=done` |

## 6. 隐私与数据流向

| 环节 | 数据 | 是否上传 |
|---|---|---|
| 设备本地解析 | 用户原始对话正文 | **否**，全程留在浏览器本地 |
| 传出内容 | job spec / cognition | 仅结构化语义字段（intent、style、prompt、size、count） |
| 隐私边界 | 原始正文、个人信息 | **不含**在 spec 中；spec 只含生成所需语义，不含用户隐私正文 |
| 落盘产物 | engine-job / registry | 可核验的语义与状态记录，无隐私正文 |

## 7. 真实产物证据清单（6 张高清图 1536×1024 + 3 条视频）

| # | 路径 | 来源通道 | 说明 |
|---|---|---|---|
| 1 | `output/semantic/A_luminous_AI_brain_made_of_in_2026-12-16T19-04-47.png` | semantic | 发光 AI 大脑，真模型 |
| 2 | `output/semantic/A_vast_glowing_knowledge_graph_2026-12-16T19-05-23.png` | semantic | 知识图谱，真模型 |
| 3 | `output/semantic/Abstract_fractal_geometry_with_2026-12-16T19-05-06.png` | semantic | 抽象分形几何，真模型 |
| 4 | `output/semantic/Futuristic_zero_knowledge_bloc_2026-12-16T19-05-40.png` | semantic | 零知识区块链，真模型 |
| 5 | `output/engine-run/A_cyberpunk_cat__close_up_port_2026-12-16T19-15-30.png` | engine v3 | 赛博朋克猫，闭环登记 |
| 6 | `output/nn-run/A_cyberpunk_cat__close_up__neo_2026-12-16T19-20-09.png` | engine v4 | NN 驱动真生图，闭环登记 |

视频证据（复用，未新增生成）：

| # | 路径 | 来源 | 规格 |
|---|---|---|---|
| V1 | `output/nn-video/Holographic_data_stream_flowin_2026-12-16T19-32-36.mp4` | v4 NN「数据流光」语义 job，闭环登记 | 1344×768 / h264+aac / 243帧 / 10.125s |
| V2 | `output/semantic/showcase-semantic-10s.mp4` | semantic 图生视频 | 1152×768 / h264+aac / 10.125s |
| V3 | `output/showcase-10s.mp4` | v1 程序化视频（零模型） | 640×360 / h264 / 240帧 / 10.0s |

## 8. 部署 / 使用步骤

```bash
cd /workspace/agi-engine-landing/local-gen/

python3 neural_chain_v6.py --probe        # 硬件探测（本机 cuda=false / 降级 CPU）
python3 neural_chain_v6.py --train --epochs 80  # 训练全神经链 + 权重落盘
python3 neural_chain_v6.py --arch         # 14 层结构 / 参数量
python3 neural_chain_v6.py --audit        # 推理路径认知规则审计（re_calls=0）
python3 neural_chain_v6.py "画一只赛博朋克风格的猫" --trace  # 逐层张量追踪
python3 neural_chain_v6.py "画一只赛博朋克风格的猫，高清" --predict  # 全神经认知 JSON
python3 neural_chain_v6.py "画一只赛博朋克风格的猫，高清" --job --count 1  # 引擎路由→job
# 上层 ImageGen 授权执行后：
python3 neural_brain.py --commit <job_id> <图片路径>  # 回写闭环
python3 neural_brain.py --status  # 查看登记表
```

依赖：Python 3.11、PyTorch（torch 2.15.0+cu132）、numpy、Pillow；真生图依赖上层 Agent 的 `ImageGen`/`VideoGen`（需授权）。

## 9. 诚实边界声明（不可删改）

| 未采纳说法 | 不采纳的原因 |
|---|---|
| "全球最强" 模型 | 本机无 GPU、无预训练权重、未装 `diffusers`；规模无法验证。采用可验证的轻量网络（v4 76814 / v5 全链 146914 参数），如实标注规模，不套"全球最强"。 |
| "GPU 直调本机" | 实测 `nvidia-smi` 不存在、`cuda_available=False`、`device_count=0`、无 ROCm/OpenCL/Vulkan，GPU 直调本机物理不可行；`pick_device` 仅适配有 GPU 的机器。 |
| "AGI / 意识" | `CognitiveNet` 是轻量认知**分类网络**（意图/风格分类），非 AGI、非意识；训练/推理全本地、零网络。 |

补充：认知网络是轻量分类模型，云端 Agent 无法远程调度用户设备算力；"设备协同"= 设备本地认知解析 + 云端编排 + 上层模型执行真生图。

## 10. 版本演进 v1 → v6.3

| 版本 | 文件 | 能力 | 算力 |
|---|---|---|---|
| v1 | `generate.py` / `chat.py` | 纯本地程序化生成（零模型） | CPU |
| v2 | `brain.py` | 双通道：local / semantic（产出 spec） | CPU |
| v3 | `neural_brain.py` | 认知模型 + 神经引擎 job 闭环 | CPU（编排） |
| v4 | `nn_brain.py` | 真 PyTorch Transformer + GPU 直调适配 + 权重落盘 | CPU 本机 / GPU 自动 |
| v5 | `neural_chain.py` | 全神经网络链：12 层 nn.Module（主体指针/质量/数量/时长/prompt 决策/引擎路由） | CPU 本机 / GPU 自动 |
| v6 | `neural_chain_v6.py` | 全神经化：14 层，CharCleanNet/PromptTokenNet/ChannelNet 把 v5 残留正则/阈值/if-else 全部神经化，推理认知决策零规则 | CPU 本机 / GPU 自动 |
| v6.1 | `neural_chain_v6.py` | 图/文/视频全覆盖：新增 text 意图 + TextGen 引擎 + 4 类文本风格，4 意图/4 引擎，本机 CPU 端到端重训 | CPU 本机（无 GPU）/ GPU 自动 |
| v6.2 | `neural_chain_v6.py` / `device-cognition.html` | 文本题材/长度维度 + 前端接入：新增 GenreNet（题材 7 类）+ TextLengthNet（长度 4 档）两个神经头（16 层），submit_job 按神经题材/长度出参，前端同步图/文/视频+题材长度 | CPU 本机（无 GPU）/ GPU 自动 |
| v6.3 | `local_text_gen.py` / `local_pixel_gen.py` | **本地轻量生成**：大脑 cog 条件化驱动本机字符级 GPT（短文）+ 条件卷积解码器（32×32 图案），CPU 端到端可训练可推理、零网络零积分；10 Agent 团队全网论文/GitHub 扫描落地 | CPU 本机（无 GPU） |

> v6.3 本地生成权重：`output/local-text-gen/char_gpt.pt`（126720 参数/3780 样本/15 epoch/loss 0.189）、`output/local-pixel-gen/cond_decoder.pt`（356515 参数/10080 样本/40 epoch/loss 0.00163）。SDPA 融合注意力 + 向量化训练，CPU 分钟级。二者均为弱监督轻量模型，非 LLM/非语义文生图，与上层工具互补非替代（详见 README 诚实边界）。

> v4 权重：`output/nn-brain/cognitive_net.pt`（318KB，408 样本，意图风格 100%）。
> v5 权重：`output/neural-chain/neural_chain.pt`（12 层/146914 参数/7 头 1.0）。
> v6.2 权重：`output/neural-chain-v6/neural_chain_v6.pt`（16 层/183765 参数；7844 样本本机 CPU 80 epoch 约 19 分钟；4 意图/4 引擎 + 题材 7 类/长度 4 档；eval 11 头全 1.0、全量端到端 intent/engine/genre/text_len/subject 五头全 1.0，详见 `train_report.json`；`--audit` 推理 re_calls=0；ContextEncoder 已修复 PyTorch 2.x train/eval padding-mask 表示分歧，不虚报精度）。前端 `device-cognition.html` 为纯本地规则解析器（零网络、字段与神经链兼容），与后端全神经链是两条独立实现。
> v6 已接入 `chat.py` / `dialog2image.py`（source=`neural_chain_v6`，v5/v4 作回退）。
