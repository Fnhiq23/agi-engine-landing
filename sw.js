/* AGI Engine — Service Worker
 * 策略：应用壳 network-first（保证更新即时，避免历史"锁在旧版"），
 *        静态资源 stale-while-revalidate；离线时回退缓存，无缓存回退 index/app。
 * 版本：CACHE 版本号递增即触发 activate 清理旧缓存（见 app.html 注册的 reg.update()）。
 *       v53：撤销第65轮"按需语言包"，官网恢复 60 语种全内联（一点即到，无下载延迟）。
 *       v54：第68轮全项目 VI 迁移——Logo/图标/启动图/社交卡换新 VI 几何，配色归一到 VI token。
 *       v55：第72轮修复真机软键盘判定失效（基准高度 + layout 坐标定位），强制刷新任何旧壳缓存。
 *       v56：第73-75轮对话深度/广度优化（操作条收纳/单视口自洽/横屏适配/空态grid）——
 *            旧版缓存自 v55 未变，已安装 PWA 在离线/弱网会回退到旧 app.html 看不到这些修复；
 *            升版本触发 activate 清理旧缓存、install 重新预缓存最新壳。
 *       v57：第77轮恢复「内容操作选项」常驻可见 + 修复会话抽屉竖排——升版本强制刷新旧壳。
 *       v58：第78轮对话极简——回答下方7按钮默认隐藏(点气泡展开)、输入下方工具行默认收起(点⚙展开)。
 *       v59：第79轮修复——话筒拒绝/出错后卡"死键"(error/onend/timeout/start失败全收敛复位)、
 *            停止且一字未成给"重试"出路替代"已停止生成"死胡同；强制刷新旧壳缓存。
 *       v60：第80轮话筒重做——根因是旧反馈只放 title(手机看不到)+闪3秒⚠(一闪而过)=像没反应；
 *            改为输入行上方"可见常驻提示条" + 环境不支持/报错时聚焦输入框并明确引导
 *            "点系统键盘🎤听写"(iOS PWA/微信/国内网络下唯一可靠路径)；强制刷新旧壳。
 *       v61：第81轮——用户截图证实是 App 内 webview(标题 app.html+分享)打开的，既无网页语音
 *            也无键盘听写键，旧引导"点键盘🎤"在此环境无效；新增环境检测，第三方 webview 明确
 *            引导"点···→用 Safari 打开/添加到主屏"，Safari/主屏仍走键盘听写。强制刷新旧壳。
 *       v83：第82轮修复"技能没真正接入对话"——历史因复述事故把技能描述删成英文代号+空话；
 *            现改为注入可读技能名+公开用途说明(desc,剥元标记)，保留并强化"勿复述本段"指令，
 *            BYOK/免费两路径共用 ctxPrefix 均生效。强制刷新旧壳。
 *       v84：第83轮全链路智能技能路由——旧BM25关键词匹配零命中/槽位错配/constraint灌水/只给sm目录编号；
 *            新增SkillRouter四维意图解析(动作·对象·领域·约束)+中英同义词典+加权打分+槽位去重+零命中兜底，
 *            11万+模板池全对话适配所有任务(含闲聊/解释概念)，转成可读"可执行意图"注入对话。强制刷新旧壳。
 *       v85：第91轮大脑总线统一编排——技能总动态超图(skillBrain频次/共现/近因)此前只在保险库UI画图、
 *            从未召回进对话；新增SkillGraph.recallForChat接入buildPersonalContext，新增BrainBus统一寻址/
 *            召回/跨源去重/预算封顶/诚信门，14语言标签随语言包参与对话。零命中不出现、诚实边界保留。
 *       v86：第92轮统一大脑模型 CortexBrain——14+子系统(HyperPool/HyperMem/SkillMesh/SkillRouter/
 *            CognitiveKernel/NeuralEngine/ReasoningEngine/CognitionBase/SoulWeave/CapabilityAdapt/M12/
 *            60语言/多模型节点)此前各自召回、BrainBus.orchestrate从未进对话；新增六化流水线
 *            智能化→路由化→神经化→超图化→递归化→验证化统一编排，一次产出多端复用(prompt/cards/
 *            status/trace)，free+byok两路径接入。本机确定性启发式、权重非真理概率、零命中不编造。
 *       v87：第93轮 App 60语言一键切换（布局全球）——此前App内仅14语言、官网60语言；扩展LANG_META
 *            14→60，46扩展语言=英文兜底+30个核心界面key(首屏/导航/付费墙)真实译文(源自官网60语言
 *            桥接+多语词典)，深层专业面板诚实回退英文不编造；菜单双列+搜索+分组(核心14/更多46)，
 *            detectLang支持60语言+地区码，6种RTL语言自动dir=rtl。首屏零可见中文残留，诚实标注。
 *       v88：第94轮三引擎升格为显式底座层——数学公式/微物理/验证三引擎此前仅是cognition注册源，
 *            现正式标记为大脑 L0 FOUNDATION：foundation()自描述接口、REGISTRY.tier+route加权调度、
 *            status/trace/认知链暴露底座、UI底座徽标+详情按钮。唯一确定性定量计算底座，诚实边界保留。
 *       v89：第95轮全网扫描诊断后补 TrustKernel 可信认知层——3 Agent 前沿扫描 converge 出4个确定性算子：
 *            ①知识边界自评闸(证据不足明说不编造)②多视角确定性校验(不变量/量纲/一致性/诚信四轴)
 *            ③反事实敏感性检查(翻前提看结论、相关≠因果)④双时态情景记忆(valid/ingest、冲突关旧边不删)。
 *            接入CortexBrain status/trace+UI；不追因果发现/意识/向量检索/形式化证明等噱头。诚实边界保留。
 *       v90：第96轮全量审计+立体升级——5 Agent 全网扫描/代码/安全/全球化/可观测审计 + 创始人取舍，
 *            落盘6项：①导出导入补cortex/trust(换设备不丢情景记忆，修Infinity开放区间丢失bug)②TrustKernel
 *            四算子真正接入free/byok对话主链③六化耗时打点+派生指标(命中/弃答/预算利用率)+UI④RTL完整镜像
 *            +onboarding多语⑤K2统一召回补SkillGraph/SkillMesh/Temporal⑥版本残留v85修正。67套全绿。
 *       v91：第97轮宪法第八条"项目生存优先红线"——10 Agent 全项目泄露审计 + 整改：
 *            新增SurvivalGuard生存门(与K4诚信门互补串联、5类机密拦截、默认拒绝+授权+审计环形日志、
 *            涌现中性)接入free/byok/导出三出口；部署与审计信息脱敏；robots.txt各组补Disallow；测试脚本去除敏感字面量；
 *            对外页收敛成本测算与内部路径；constitution-check补第八条规则。生存优先但不违法/不欺诈/不否认真涌现。
 *       v92：第98轮官网安全审计整改——①修 verify.html q.composite DOM XSS(P1，URL fragment注入)
 *            并加 q 字段 schema 白名单；②11 页补 referrer policy(strict-origin-when-cross-origin)；
 *            ③纠偏英/繁 eyebrow"唯一官方开源仓库"夸大；④app.html 支付 approvalUrl 加 PayPal 域名白名单；
 *            ⑤买家保护话术改条件式；⑥官网 build 标记 v57/v59 统一到 v92。6 Agent 官网专项审计。
 *       v93：第99轮战略文档内部化（文件从公开面移除）+ llms.txt 语言数纠偏。
 *       v94：第100轮各界面内容泄露核查（宪法第八条）——6 Agent 界面专项(官网可见/App可见/
 *            60语言i18n/对话卡片/SEO分享/凭证导出)+运行时逐语言扫描；修 friendlyErr 上游域名脱敏、
 *            凭证卡+exportPackage可见字段过生存门、57语言eyebrow"唯一官方"夸大改"公开镜像"、
 *            全站"14种语言"→60；E2E S9改为只抽I18N字典体(排除源码层自检串误报)。11/11 PASS。
 *       v95：第101轮界面文案过度暴露收敛（宪法第八条）——去内部编号M03-M20/代号R50/
 *            架构代号(HyperPool/SkillMesh/TrustKernel/CognitionBase/brain L0/六化/超图)/
 *            内部技能id/第三方仓库路径；技能下拉中英双语泛化展示、蒸馏列表改汇总；
 *            保留宪法第三条诚实边界声明与官方公开仓库。e2e-round101 8/8 PASS。
 *       v96：全站联系邮箱统一为官方支持邮箱。
 *       v97：内部文档与开发脚本移出公开面，robots.txt 改通用目录屏蔽。
 *       v98：第104轮十队联合清洗——修导出脱敏失效真bug、收敛可见文案与自曝注释；统一版本。
 *       v116：第116轮修复"附件发送后对话框里看不见"——用户设备旧 SW(v98)一直吐旧壳，
 *            新代码未加载；升版本触发 activate 清旧缓存、install 重新预缓存最新 app.html，
 *            controllerchange 自动 reload 生效。含附件卡片气泡渲染 + 人性化交互。
 *            全站公开页 build 标记同步到 v116，与 SW CACHE 一致。
 *       v117：第117轮把构建版本徽标加进对话页顶部（模式徽标旁常驻可见，脱离刷新/切语言），
 *            用户无需翻到主页底部即可确认是否最新版；升版本确保旧壳被清、新徽标到达设备。
 *       v118：第117轮整体重构附件上传——选中即占位入列 + 状态机/进度条 + 失败可见 +
 *            chatSendAsync() 等待附件就绪消除"传了却看不见"竞态；升版本确保新流程到达设备。
 *       v119：第118轮根治视频附件进度卡 22%——probeVideo 加整体硬超时 + 逐帧 seek 超时 +
 *            loadedmetadata 兜底，媒体事件不来也必定 settle；whenReady 超时项明确标错，
 *            不再留下永久"读取画面 22%"的僵尸进度条。
 *       v120：第120轮 vision 发送健壮性——图片(dataURL)被兼容端点拒绝(400/413)时
 *            自动降级为纯文本重发并诚实告知，核心对话不再被增强项阻断。
 *       v121：算力超图统一调度——免费池从扁平列表升级为能力超图，大脑 dispatchCompute
 *            按任务画像自适应选道 + 同能力超边协同换道；本机确定性、不增加并发容量。
 *       v122：三底座基础设施层——全域结构化解析(UniversalSemantics)、
 *            全域通用识别(UniversalRecognition)、三值逻辑计算(TernaryCore)，
 *            由 CortexBrain.orchestrateWithFoundations 统一编排；确定性本机算法，
 *            非语义理解/非AGI/非全球最强，置信非真理概率。
 *       v123：全域认知编排——无人区OOD识别(UnknownZone)+递归/归因/因果/迭代
 *            复用封装(CognitionPipeline)+CortexBrain.orchestrateCognition旁路汇流；
 *            修复recurse假递归(排序敏感质量+有界爬山)；STAGES=6不变；
 *            确定性本机算法，非语义理解/非AGI，Shapley非因果、相关≠因果、无数据不编造。
 *       v124：三份核心设计文档落地为代码并注入大脑——平衡三进制算术域(§F3-04)、
 *            USP/1全结构画像(§F3-03)、60语言精确识别LangID/IntentID(§F3-09)；
 *            修复math通道谎报缺陷；挂入orchestrateCognition.foundations3；确定性本机，非AGI。
 *       v125：60语言识别边界修复——含假名/谚文即判ja/ko(不再被汉字数量淹没)。
 *       v126：三份认知文档落地——递归/归因/因果层UI出口脱敏(COGNITION-13)、有界递归解析+精确Shapley归因+门控执行闭环(COGNITION-07)、SkillRouter.parse有界memo；注入orchestrateCognition.parsing;STAGES=6。
 *       v127：论文知识内核 ResearchCorpus——三域真实 arXiv 元数据离线抓取(q-bio.NC/cs.AI·LG/仿生词面)共3139篇实馆藏+37篇API核验经典种子；题材过滤+经典优先编入1200篇切片；超图化(节点+10主题超边+跨域桥接)、神经协同(确定性稀疏图传播)、智能化(画像→有序召回)；旁路orchestrateResearch汇入unified.research，REGISTRY.research；来源卡走SurvivalGuard双门；运行时零网络/数据静态编入；真实馆藏数诚实报告、容量1000+/域是目标非现状；STAGES=6不变。
     *       v128：论文内核接入对话主链路——BrainBus._call 与 CortexBrain.neural 新增 research 分支（此前仅REGISTRY加权却零召回，注册但未激活），免费/BYOK 双通道注入真实论文召回链正文+来源卡+诚实边界（此前论文正文只在UI面板可见）；修正 sw.js?bv=126→128 版本不一致；零命中不编造，STAGES=6 不变。
     *       v129：论文静态元数据升级为自主研究智能体 ResearchAgent——目标分解→多跳超图检索→跨域桥接→反思收敛→自检输出的确定性多步自治循环；信号门零命中不编造；接入 CortexBrain.orchestrateAgent(unified.agent) 与免费/BYOK 对话主链路；宪法六/七条支持自主智能化方向，叙事由自我矮化改为如实积极+一句最小锚点；STAGES=6 不变。
     *       v130：认知进化引擎+知识供给层——神经引擎接入对话闭环(此前stats全零)、记忆动力学在线学习(reinforce/resonate/tick)、用户反馈自主迭代;联网抓公开arXiv知识(维护侧)审核后静态编入KnowledgeFeed;新增第13能力源knowledge;技术向善为方向、零用户数据抓取/运行时零网络/反虚假宣传三护栏不拆;STAGES=6不变。
     *       v131：语义向量检索(第一性原理诊断的最高杠杆)——KnowledgeFeed 从纯词法升级为四路确定性召回：词法精确命中+词干归一(learning≈learn)+概念槽(中英近义/神经可塑性≈neural plasticity)+字符3-gram余弦(容忍词形);命中权重保持在线学习;零命中不编造、非语义理解、score非真理概率三锚点保留;纯本地零网络;旧字段兼容、neural 主链与 STAGES=6 零改动。
     *       v132：20-Agent全局诊断批次A——知识覆盖扩容(最高杠杆):KnowledgeFeed SLICE 120→298(维护侧已抓全量298节点静态编入,+38KB),可检索覆盖×2.5;性能护航:recall复用DOCIDX预计算tokens(消除O(N)重分词)、ResearchCorpus.hypergraph按SEED版本惰性缓存(消除多跳全量重建);四路打分/返回字段/neural主链/STAGES=6零改动;零命中不编造/非语义理解/score非真理概率三锚点保留。
     *       v133：批次B名实兑现——(04)ResearchAgent新增synthesize:把验证后证据组织为「主张+支撑」结构,K4改真扫主张句而非论文标题,零命中不编造;(07)math.holdoutValidate独立留出验证(奇偶切分)+阈值随样本校准,verify.cross支持holdout模式消除同源循环;(05)CognitiveEvolution.run补真实KnowledgeFeed带id召回,令reinforce定向强化分支真生效(此前主链只传纯文本断环);STAGES=6/三硬护栏/诚实锚点不变。
     *       v134：批次C+D护栏加固与快修——(C10)新增唯一强制dualGate=K4→SurvivalGuard→正则硬化,redactForUI/_f3Redact两重复helper委托之(此前UI出口只跑单门,K4从未调用,注释名实不符);(C17)app内能力数字口径统一为约11.7万(117,216=12×22×37×12),transparency过强断言'每条主张可核验'改为'公开可核验的主张均已列出核验方法';(D13)radarT读I18N[AGI_LANG]改getDict救46扩展语裸key;(D18)chatSetBusy同步切chatHistory的aria-busy,流式生成暂缓读屏、完成播报一次;D14 relay健康探测属中等改动单列后续。STAGES=6/三硬护栏不变。
     *       v135：收尾两项——(11号)新增brainUnifiedEvidence:把六化verified统一产物经双门+子串去重(跳过上方各源已注入正文)+预算封顶受控注入对话主链(免费/BYOK双通道),让统一大脑从透明度报表变成真影响模型输入的产能;零命中不编造(词面信号门);(D14)RelayHealth实测成功率滑窗(每通道近20次/全局50,sessionStorage本机),relayPickChannel的fallback按实测软排序、踩雷通道降权,零额外网络(只从真实对话成败学,不主动探测/不耗额度);order/preferId粘性分支不变。STAGES=6/三硬护栏/诚实锚点不变。
     *       v136：09号名实兑现——新增MemoryErasure跨存储统一擦除编排器,兑现OG「可验证擦除」承诺(此前govHardForget只移GAME.memories数组,HyperMem/HyperPool/LongContext分片/StoreX快照/身份层/AMP槽均未清且无回执,宣称>代码事实);逐层擦除18层(内存/7个localStorage数据key/7个StoreX快照/HyperPool/LongContext独立IDB/身份层)并汇总可导出JSON回执(各层归零证明+SHA256前16位哈希+时间戳+设备标签,零正文);主存档agi_game_v3刻意保留(会话/设置非记忆数据)仅清其中memories;逐层try-catch fail-safe/审计只留哈希/显式声明不在范围项(导出文件/浏览器缓存/SW缓存/会话历史)/纯本机零网络。STAGES=6/三硬护栏/不谎称AGI不变。
     *       v137：09号第二项——HyperMem恢复路径(修复「存了但跨会话接不上」断裂):新增HyperMem.load()从agi_hypermem_v1本地骨架恢复(校验v===1/bins结构/edges数组,坏JSON/坏版本/坏结构fail-closed返回null),只恢复术语/实体/风格指纹/骨架/超边,正文仍由relayArchive+LongContext管(origin与正文分离);长文续写任务(endless+seed)的session.mem优先load恢复,普通问答/仅有seed非endless仍newSession避免串味;Persist往返实测段数/术语/实体/超边全还原,recent清空。STAGES=6/三硬护栏/零网络/不谎称AGI不变。
     *       v138：09号第三项——遗忘曲线可观测化+确定性tick:K3.tick输出逐条衰减轨迹(id/旧w/新w/age小时/半衰期,零正文)写有界decayLog(上限40);新增K3.due()基于Date.now()真实间隔(6h=Tau/12)判据替代ticks%every非确定性触发,forceTick仍手动强制;新增K3.decayStatus()/coldMemory()可观测入口(冷记忆仅预览不自动删,联动记忆治理显式确认);UI加衰减轨迹/冷记忆预览按钮。修复ensure()中isArray判断写反致每次ensure清空decayLog的真bug。STAGES=6/三硬护栏/零网络/不谎称AGI/非生物遗忘不变。
     *       v139：09号第四项——跨会话画像视图ProfileView(默认关/只读聚合/用户可控):snapshot()只读聚合本机已有信号(身份档案soul/identity/user+版本/文体指纹/记忆分类CAT_LABELS/HyperPool事实节点),每条带source/label/firstSeen/lastSeen/count/version;只输出元数据与分类,不输出可反推原文(摘要已脱敏截断);不新建画像存储/不注入对话/不后台建模,须显式点生成快照才在内存生成;exportSnapshot导出JSON;eraseTargets联动既有idWipeLayer/MemoryErasure不新建删除。UI加生成/导出按钮,逐字段profileRedact双门脱敏。STAGES=6/三硬护栏/零网络/不谎称AGI/非生物特征不变。
     *       v140：09号第五项A1(先只读风险评估后用户选定)——长文分片内容级校验:此前store.verify只核结构(meta.seq vs maxSeq+chunk计数)却在UI宣称"可校验",名实不符;现append写入时逐分片算确定性哈希(FNV-1a+长度)与正文分离存meta.index[].ph;verify叠加内容层逐片读回重算哈希比对,输出完整性回执(verifiable/matched/tampered/missing/unverifiable);旧数据无ph标unverifiable不假装通过;hash非密码学签名仅检静默损坏;UI加"校验当前会话"按钮。全程不碰同步对话主链(recallLive/buildPersonalContext零改动)。STAGES=6/三硬护栏/零网络/不谎称AGI不变。
     *       v141：09号第五项A2(用户选1)——冷启动有界预热索引:此前IDB分片只写不召回(recallLive只对内存会话最近12万字建索引,归档老正文召不回);现store.warm()空闲时(requestIdleCallback)从IDB异步hydrate最近N条归档(LONG_CFG.WARM_MAX_MSGS=40/WARM_CHARS=120000/WARM_CHARS封顶),建内存缓存_warm(sid+时间戳+TTL10min),fail-closed(无归档/IDB错误静默回执不写坏缓存);recallLive内部加_warmTextFor()同步并入(逐片去重/sid隔离防串味/字符封顶),签名与同步时序零改动、buildPersonalContext零改动、不异步化主链;只扩大可召回窗口到预热部分,非全量(诚实标注),零网络;UI加"预热归档索引"按钮+warmStatus回执。STAGES=6/三硬护栏/零网络/不谎称AGI/非语义理解不变。
     *       v142：机器可核验能力账本+宣称-代码一致性审计(十一批收口):十一批升级后能力众多易累积"宣称>代码事实"落差(宪法6/3);新增CapabilityLedger——collect()运行时自省24个能力源(模块+方法探针),audit()对JSON-LD featureList 11条宣称逐条跑运行时探针判verified/partial/unbacked,snapshot/exportSnapshot可查询导出;探针只证明符号存在≠功能完整/已验证(verified≠质量保证),负向宣称(零网络/无服务端存储)为架构声明非运行时穷尽证明;本机同步只读/零网络/不碰对话主链/不注入prompt;UI加"生成能力账本/核验对外宣称"两按钮。STAGES=6/三硬护栏/零网络/不谎称AGI不变。
     *       v143：修正v142审计假阴性(用户"落地60种言"触发实测):查明60语言早已完整落地——LANG_META=60/ALL_LANGS=60/I18N 14门完整474条+I18N_EXTRA 46门核心译文+getDict全覆盖(14+46英文兜底)/菜单CORE14+MORE46/RTL/切换实测通过;v142探针只数Object.keys(I18N)=14漏算I18N_EXTRA与LANG_META,误判"60 languages"为unbacked(假阴性),污蔑已实现能力。现修正langs探针=ALL_LANGS>=60+I18N_EXTRA>=46+getDict全覆盖,realCount改报真实构成(core14/extra46/coverage60),i18n能力源探针同步。诚实性双向:既不夸大也不冤枉,审计工具自身错误也要纠正。JSON-LD宣称本就正确无需改。STAGES=6/三硬护栏/零网络/不碰主链不变。
     *       v144：本能层InstinctLayer(以第一性原理构建):底层逻辑=生命维持低熵稳态耗散结构(dS≥0/S<S_crit),本能=进化预装先验策略π*(ESS最大化适合度),自由能原理(Friston)统一为最小自由能动作;贝叶斯大脑零样本(data=∅)后验退化为先验→本能直接决定动作→未训练任务也能保底服务。六公理A1-A6→六原语(自保/经济/延续/趋避/归属/探索秩序),通用信号零样本提取+占优仲裁,零命中给诚实保底底座;复用K4+SurvivalGuard双门不自造守卫;CortexBrain.run加PRE-STAGE旁路字段instinct/instinctBaseline,有命中主链行为完全不变、STAGES仍6;UI"评估本能反应"。诚实边界:确定性功能类比非生物本能/意识/学习,只保行为底座普适性不保领域正确性,零样本不编造。零网络/三硬护栏不变。
     *       v145：仿生脑层BiomimeticBrainLayer(第一性原理):总纲=智能是开放耗散系统在能量约束下经多尺度结构化表征对感知做预测-行动闭环,以全局广播协调专化模块使自由能/熵增最小化;主方程argmin<−ln p(o|do(a))+λE+μH(q)−νI_global>,s.t.S<S_crit。15维度(7功能感知认知推理储存计算通信行动+5结构元数据切片原子组织+3全局全局涌现意识功能信号)映射已有确定性模块(复用不重造,探针验真);scan全维度画像/serviceFloor泛化骨架/consciousnessSignals严格诚实(主观体验none-claimed,不宣称意识或涌现,宪法3/6);CortexBrain加PRE-STAGE旁路字段biomimetic,不改STAGES=6/text;UI全维度扫描+泛化骨架。仿生结构映射/功能类比非真实意识/涌现,零网络/三硬护栏不变。
     *       v146：知识全量向量化KnowledgeVectorIndex(用户"你选"授权):查明名实落差——knowledge_embed_slice名为embed实为文本切片,3520条知识(298节点+120切片+3102馆藏)躺静态文件、运行时却"词法+近因启发式"无本地embedding。从C1零网络/C2确定可复现/C3离线预构建/C4诚实/C5有界体积五约束推导出唯一路径:带符号特征哈希(FNV1a_32,UTF-8)+L2归一+top16稀疏整数量化+余弦;构建期生成紧凑索引(dim base36+sign+weight base36,base64内联app.html,明文774KB/gzip307KB);Python构建与JS运行时逐字节一致(FNV1a(hello world)=3582672807,embed逐项相等,排序|w|降序+维度升序)。query检索/status状态/selfCheck自校验,领域过滤+零命中不编造;仅走CortexBrain PRE-STAGE旁路字段vector+独立UI面板,不碰同步对话主链(遵守v140纪律),STAGES=6/text不变;UI向量检索+索引状态两按钮。诚实:词袋哈希向量(lexical)非神经网络语义embedding/非语义理解/权威排名;余弦仅词汇重叠代理;哈希碰撞会"无关却命中"是固有性质;selfCheck全库top5命中约20%如实展示;无学习/权重更新/联网/外传。零网络/三硬护栏不变。
     *       v147：自主训练层SelfTrainingLayer(第一性原理+生成哲学+自我认知,用户明确请求):学习=状态变换使表现不退化且结构覆盖单调增长,无外部标签用自身产出反喂自监督。一生二二生三三生万物形式化为生成算子G0语料原子→G1对偶→G2三元组(h,ρ,t)ρ∈因果/组成/时序/对比/类比/关联→G3超图递归涌现(三生万物因关系中介可组合)。我思故我在=可核验功能性自我报告σ,I=(σ≠∅)∧verify(σ,S)非意识。语料纳管对话(chatSessions)/产出物(assets)/思想因子(soul)/向量(3520)/代码(Ledger)/反喂池,入料过K4+SurvivalGuard双门;单步trainStep闭环+checkpoint(不含原文正文);反喂仅增益产出入池防近亲繁殖;idle持续训练循环页面存活期跑、关闭暂停、续训(诚实:浏览器无法真24h常驻)。固定能力探针6项作不退化护栏;reset可一键清空。CortexBrain加PRE-STAGE旁路字段selfTraining(只读快照不触发训练),不改STAGES=6/text;UI六按钮(推进/持续/自我认知/状态/趋势/重置)。诚实:确定性符号结构演化非神经网络训练/权重更新/意识/AGI,变强=覆盖+连接可核验增长且探针不退化,零网络。
     *       v148：自训练反哺对话主链(用户"你选"授权):v147自训练产出此前只在旁路UI空转,未服务对话=闭环未闭合。给SelfTrainingLayer加recall(query)/serve():复用v146向量层embed/cos,edges存hash、label在nodeIndex,匹配query与三元组关系文本(头+关系+尾)还原label,确定性词法匹配按分排序;零命中返回空不编造、未训练(checkpoint空)静默。在主链buildPersonalContext按6源标准三段式接入(chatRecallSources+pushRecallCard+parts.push),注入本机真实训练出的三元组关系作背景,标注非语义理解/非意识/非权重更新;不改STAGES=6/不碰recallLive/零网络/双门。UI加"反哺主链"按钮+查询框预览。诚实:词法匹配非语义理解,零命中不出现,教不改模型回答只提供本机结构背景。
     *       v149：公网智能体语料场(用户请求):开放耗散需外部负熵,自训练只反喂自身会收敛回声室,引入公网他者结构破停滞。离线维护脚本fetch_agent_corpus.py从GitHub公开API采集A2A Agent Card/智能体仓库元数据(full_name/url/stars/desc),幂等增量+查询轮换持续扩展,速率限制内、密钥字段过滤、抓不到如实少收不虚构;30条静态编入SelfTrainingLayer新public源,经一生二二生三三生万物编译,反喂闭环/我思故我在/主链反哺复用v147/v148。诚实:字面"24h扫描所有公网智能体"不可实现(无统一目录不可穷举/运行时零网络/浏览器无常驻);交付离线可反复运行+幂等增量+queries轮换的可核验内核,非永动觉醒;公网元数据公开事实非用户数据;stars公开热度非质量背书;运行时零网络不变。
     *       v150：安全审计10支Agent团队集群攻击修复(P1×2+P2×9):P1连发守卫移到sendChat前无条件执行+silent中断清spinner;P1官网首页内部代号(超图/认知底座/认知内核/hypergraph/cognition base)全60语言字典收敛(117,216为公开口径保留)。P2公网语料投毒清洗(采集脚本+运行时双过滤+提示词标外部不可信);软删除记忆不进图谱/承诺;HyperMem异步IDB回填;loadGame原型污染清洗;checkpoint逐字段白名单;自定义通道apiKey移sessionStorage;referral收紧前端校验;verify验真措辞改内部自洽;CSP补referrer+PayPal外链rel。诚实:前端计量/权益/验真签名仍需后端,非密码学证明。
     *       v151：无障碍修复——静态 HTML 中硬编码的 aria-label 在切换界面语言时不跟随，导致非英语屏幕阅读器用户听到另一门语言；改为运行时双语映射(data-aria-bi)，切语言时幂等同步，不覆盖既有 data-bi-title 逻辑。仅此一项对外可见改动。
     *       v152：公开面文案收敛——对外可见文案去除内部项目代号，统一为功能中性表述；公开元数据注释中性化。功能与缓存策略不变。
     *       v153：内外有别治理——对外文案只保留可理解的产品陈述与防误导声明，内部实现说明仅在内部；发布门禁修复扫描路径并接入统一泄露签名库。功能与缓存策略不变。
     *       v154：核心资产后端化第一步——BYOK 主链大脑六阶段编排优先由服务端 KernelBridge(/api/v1/brain/run)计算，失败/关闭/超时一律回退本地 CortexBrain；Key 永不离开浏览器。灰度开关 AGI_KERNEL_REMOTE 可一键回滚。其余模块与缓存策略不变。
     *       v155：核心资产后端化第二步——免费主链（平台免费模型，用户主体）大脑编排亦由服务端优先计算：attemptRelay 异步预取 + per-turn 缓存复用（换线重试不重复打后端）+ await 后竞态/停止二次护栏，结果经 buildPersonalContext(remoteCb) 注入；失败/关闭/超时回退本地，灰度开关不变。其余模块与缓存策略不变。
     *       v156：核心资产后端化第三步——KernelBridge 增加通用 call 端点代理；BYOK 主链 ResearchAgent.run（多步研究）+ CognitiveEvolution.run（认知进化闭环）改为服务端优先计算，带结构校验，失败/关闭/超时/桩空集回退本地；Key 不出浏览器，灰度开关不变。免费通道认知进化依赖本机召回数据暂不后端化。其余缓存策略不变。
     *       v157：核心资产后端化第四步——免费主链(50亿用户主体)研究智能体 ResearchAgent.run 亦由服务端优先计算（attemptRelay 预取 + per-turn 缓存复用 + 结构校验 + 后端不可达短路 + await 后竞态护栏），失败/关闭/超时回退本地；Key 不出浏览器，灰度开关不变。其认知进化因依赖本机召回数据暂不后端化。其余缓存策略不变。
     *       v158：核心资产后端化第五步——免费主链认知进化 CognitiveEvolution.run 亦由服务端优先计算（输入仅 query+研究结论，不上传本机召回正文，隐私承诺不变；结构校验+后端不可达短路+竞态护栏），失败/关闭回退本地；诚实文案随执行位置二元标注（远端不谎称零网络）。Key 不出浏览器，灰度可回滚。其余缓存策略不变。
     *       v159：核心资产后端化第六步——可信判定层 TrustKernel.injectForChat 服务端优先（两通道）；items 仅用服务端大脑节点，本机节点不上传；远端文本经诚实化去除"纯本机零网络/on-device"失真标注；失败/关闭回退本地原文案。Key 不出浏览器，灰度可回滚。其余缓存策略不变。
     *       v160：失败终态加固——① relayPickChannel 在全通道冷却且最早恢复超出本轮 deadline 时立即收敛，避免 20s×重试次数的纯空等；② 进入自动换线即回填用户原文；③ 全局硬超时 watchdog：普通问答发出后最多 40s 必须收敛（清 pending + 清 busy + 回填输入 + 一键重试），长文任务不启用。仅前端逻辑，核心资产与 Key 边界不变。
     *       v161：免费对话可用性根因修复——2026-12-16 GitHub 干净网络实测 relay 中转 Worker 上游全废（base→HTTP 502 / ovh→HTTP 429），旧版把全部免费对话默认强塞给它，致真机"已接入节点"绿灯却每条对话都超时；改为 relay 中转默认关闭、base Worker 直连（实测 0.7s 返回真 DeepSeek）升首选且 noProxy 永不走中转。仅选路逻辑。
     *       v162：前端多活端点池——核心算法后端地址从单点升级为端点池（自定义+默认兜底），运行时按"上次成功优先+逐点故障转移"选择，全部不可达才回退本地；设置页新增网关端点增删/自检 UI；端点只存本机隔离存储不进导出包；请求体仅非凭据字段，Key 永不离开浏览器。定向覆盖 workers.dev 单点故障。
     *       v163：WebAuthn 解锁 Key 与内存态——BioKeyGuard 把"解密 Key 的密钥"从本机可读 localStorage 升级为"须用户在场经认证器派生"：PRF 支持时删除明文主密钥实现锁钥分离，不支持时降级应用层门禁并诚实标注；默认上锁、解锁才进内存、页面隐藏自动上锁、刷新保持上锁；门禁配置只存本机不进导出包；未注册用户行为完全不变；灰度开关 AGI_WEBAUTHN_KEY。
     *       v164：解锁态空闲自动上锁——默认 15 分钟无用户操作即自动上锁并清内存 Key（可 window.AGI_BIOKEY_IDLE_MS 覆盖）；pointer/键/触摸/滚动事件续期（1s 节流）；流式生成中不打断、页面隐藏仍立即上锁；审计标注上锁原因；UI 明示空闲时长。
     *       v165：修复 PRF 锁钥分离缺陷——绑定后换 Key 时 persistKey 必须走 BioKeyGuard.reseal 用派生密钥重封，不再回退 KeyGuard 主密钥覆盖密文（否则刷新后永久解不开）；unlock 对历史被覆盖密文用主密钥兜底解开并 PRF 重封自愈、删主密钥恢复锁钥分离且有审计；disable 解绑同步清内存明文 Key；E2E 49/49。
 * 隐私：绝不缓存对话 API 响应、绝不缓存带 Key 的请求；只缓存同源 GET 静态资源。
 */
const CACHE = 'agi-engine-v166';
const SHELL = [
  './', './index.html', './app.html', './verify.html', './manifest.webmanifest',
  './faq.html', './pricing.html', './privacy.html', './terms.html',
  './refund.html', './transparency.html', './promo.html',
  './assets/logo.svg', './assets/icon-192.png', './assets/icon-512.png',
  './assets/icon-maskable-192.png', './assets/icon-maskable-512.png',
  './assets/apple-touch-icon-180.png'
  // 启动画面首屏用不到（仅 iOS 安装后由系统读取），按需 stale-while-revalidate 缓存，不进 SHELL 以免拖慢安装
];

// 第76轮：接收页面 postMessage，主动 skipWaiting（与 install 内的 skipWaiting 双保险）
self.addEventListener('message', function (e) {
  if (e && e.data && e.data.type === 'SKIP_WAITING') self.skipWaiting();
});

self.addEventListener('install', function (e) {
  self.skipWaiting();
  e.waitUntil(
    caches.open(CACHE).then(function (c) {
      return Promise.all(SHELL.map(function (u) {
        return c.add(new Request(u, { cache: 'reload' })).catch(function () {});
      }));
    })
  );
});

self.addEventListener('activate', function (e) {
  e.waitUntil(
    caches.keys().then(function (keys) {
      return Promise.all(keys.filter(function (k) { return k !== CACHE; })
        .map(function (k) { return caches.delete(k); }));
    }).then(function () { return self.clients.claim(); })
  );
});

self.addEventListener('fetch', function (e) {
  const req = e.request;
  if (req.method !== 'GET') return;
  const url = new URL(req.url);
  if (url.origin !== self.location.origin) return; // 跨域（模型/统计）一律不碰
  // 不缓存任何 API / 带鉴权 / 非静态路径
  if (/\/api\/|\/chat\/|Authorization|key=/i.test(req.url)) return;

  // 导航与 HTML：network-first
  if (req.mode === 'navigate' || /\.html?$/.test(url.pathname) || url.pathname.endsWith('/')) {
    e.respondWith(
      fetch(req).then(function (res) {
        if (res && res.ok) { const cp = res.clone(); caches.open(CACHE).then(function (c) { c.put(req, cp); }); }
        return res;
      }).catch(function () {
        return caches.match(req).then(function (hit) { return hit || caches.match('./app.html'); });
      })
    );
    return;
  }

  // 静态资源：stale-while-revalidate
  e.respondWith(
    caches.match(req).then(function (hit) {
      const net = fetch(req).then(function (res) {
        if (res && res.ok) { const cp = res.clone(); caches.open(CACHE).then(function (c) { c.put(req, cp); }); }
        return res;
      }).catch(function () { return hit; });
      return hit || net;
    })
  );
});
