# Dataset Acquisition Report

**Project:** AI Knowledge & Memory Engine  
**Run date:** 2026-12-23  
**Tooling version:** 3.0.0  
**Status:** PASS WITH LIMITATIONS  

## 1. Executive summary

- Sources registered: 6.
- Raw files currently present: 271.
- Selected artifacts currently present: 26.
- Evaluation-only artifacts currently present: 28.
- Validation errors: 0.
- This utility did not run model evaluation or implement any AI engine.

## 2. Environment

- OS: Windows-11-10.0.26300-SP0.
- Python: 3.12.16.
- huggingface_hub: 2.8.0.
- pyarrow: 27.0.0.
- Free disk at report time: 73,031,749,632 bytes.
- HF authentication: public/unauthenticated.
- Changed files in Git: 10.
- Git ignore: PASS — all generated-data directories are ignored.

## 3. Source inspection

| Dataset | Repository / revision | Licence | Files inspected | Notes |
|---|---|---|---:|---|
| agent_memory_benchmark | `kushalicious/agent-memory-benchmark / 292f72831b7817d64573c6db81bce97ce0e488dc` | `mit` | 4 | — |
| locomo | `snap-research/LoCoMo / 3eb6f2c585f5e1699204e3c3bdf7adc5c28cb376` | `CC-BY-NC-4.0 (verify data-specific terms)` | 98 | — |
| longmemeval | `xiaowu0162/longmemeval-cleaned / 98d7416c24c778c2fee6e6f3006e7a073259d48f` | `mit` | 5 | — |
| memoryagentbench | `ai-hyz/MemoryAgentBench / 7ea066982b140a19337e17e60d45d4076e042faf` | `mit` | 7 | — |
| omnidocbench | `opendatalab/OmniDocBench / aa1ee96d106dbe53d0ae59474d75c6e6d9b53fec` | `unknown` | 1662 | — |
| vectara_open_ragbench | `vectara/open_ragbench / 63f6b052ff83508b08e242db42263ee708815c26` | `cc-by-nc-4.0` | 1006 | — |

## 4. Downloads

| Dataset | File | Bytes | SHA-256 | Status |
|---|---|---:|---|---|
| agent_memory_benchmark | `data/raw/agent_memory_benchmark/revision_292f72831b78/README.md` | 1634 | `3b614a807211c62850acb9953f8c54285a63eb1e259a24cde1b9bc1b00c05440` | reused_verified |
| agent_memory_benchmark | `data/raw/agent_memory_benchmark/revision_292f72831b78/data/conversation.json` | 12928 | `c131aada769f8c1e0e53df255db2ce59c5bc4296ff87674d0d39afd5f7cd7784` | reused_verified |
| agent_memory_benchmark | `data/raw/agent_memory_benchmark/revision_292f72831b78/eval/questions.json` | 2447 | `d3b53ca1dd75e95df26b33aa00f3ce65eb6125e23ef1c89341c3091a83eff564` | reused_verified |
| locomo | `data/raw/locomo/revision_3eb6f2c585f5/README.MD` | 7109 | `9f8e6fd00a3400aa687109f40ed53715f0a2c028ee3f8c465bdfa96475640e8a` | downloaded_verified |
| locomo | `data/raw/locomo/revision_3eb6f2c585f5/LICENSE.txt` | 19347 | `41003d4a74749c0220e33dd415042164b5a1093ed401f36277234f772d22d3d0` | downloaded_verified |
| locomo | `data/raw/locomo/revision_3eb6f2c585f5/data/locomo10.json` | 2805274 | `79fa87e90f04081343b8c8debecb80a9a6842b76a7aa537dc9fdf651ea698ff4` | downloaded_verified |
| longmemeval | `data/raw/longmemeval/revision_98d7416c24c7/README.md` | 626 | `fe31783d4e5d132681a25e4192e85def8edd214094939879f5283818c0a4a3e0` | reused_verified |
| longmemeval | `data/raw/longmemeval/revision_98d7416c24c7/longmemeval_oracle.json` | 15388478 | `821a2034d219ab45846873dd14c14f12cfe7776e73527a483f9dac095d38620c` | reused_verified |
| longmemeval | `data/raw/longmemeval/revision_98d7416c24c7/longmemeval_s_cleaned.json` | 277383467 | `d6f21ea9d60a0d56f34a05b609c79c88a451d2ae03597821ea3d5a9678c3a442` | reused_verified |
| memoryagentbench | `data/raw/memoryagentbench/revision_7ea066982b14/README.md` | 9883 | `5a9fd0dc2fbab5beb081eae40f24964ad1e47da75b9a7a01f0007791845b1580` | reused_verified |
| memoryagentbench | `data/raw/memoryagentbench/revision_7ea066982b14/data/Accurate_Retrieval-00000-of-00001.parquet` | 20024386 | `56c3cd80fb6731a3e53cd1a6be3148f54df60ff2d290ee50e28f8acebf9655c1` | reused_verified |
| memoryagentbench | `data/raw/memoryagentbench/revision_7ea066982b14/data/Conflict_Resolution-00000-of-00001.parquet` | 1491588 | `24d5c3f09ce0ce15625cb9f8a98f44f0d864ca6c94d7b4ad04eb697ca3a5ff45` | reused_verified |
| memoryagentbench | `data/raw/memoryagentbench/revision_7ea066982b14/data/Long_Range_Understanding-00000-of-00001.parquet` | 49342452 | `5ab175461954db67770d4a4cb69e569b513ebb96aceb9ee79b57f67488bcd539` | reused_verified |
| memoryagentbench | `data/raw/memoryagentbench/revision_7ea066982b14/data/Test_Time_Learning-00000-of-00001.parquet` | 3947476 | `5338753be48f925d03318eed66117286e3489025fabe050a547bd086cd7d79c0` | reused_verified |
| omnidocbench | `data/raw/omnidocbench/revision_aa1ee96d106d/README.md` | 13441 | `9ac999a6615ae74009c997c4ddc8a72c52423c2b0384235b4126bdc213576e81` | reused_verified |
| omnidocbench | `data/raw/omnidocbench/revision_aa1ee96d106d/OmniDocBench.json` | 42208096 | `a45cd84b04ad8b793e775089640e6b681209abea33ead54c1828ddca35fae496` | reused_verified |
| omnidocbench | `data/raw/omnidocbench/revision_aa1ee96d106d/images/yanbaor2_yanbaoPPT_5846.jpg` | 369019 | `89c7d3bc6a84e084e465818c0582af1d72c755cba81f7466b97b6c60400f318e` | reused_verified |
| omnidocbench | `data/raw/omnidocbench/revision_aa1ee96d106d/images/page-8cbbe0d4-a3a8-4533-a620-048bebfa714b.png` | 317530 | `f76c861ffe10da07eb9ddaf202a8e4301a1e176b809c1d4f4fff8cf871f86dde` | reused_verified |
| omnidocbench | `data/raw/omnidocbench/revision_aa1ee96d106d/images/page-d1561665-5359-42fe-920c-d6e3bff81953.png` | 443653 | `8282ad01c38a151423c205bd30a21d9d049dee0e27402cc0d0270a11dd3ed34c` | reused_verified |
| omnidocbench | `data/raw/omnidocbench/revision_aa1ee96d106d/images/page-653953a1-a20e-410a-9e86-95f2bafe04f2.png` | 1061104 | `3a41a23f198db17e46fb3c1931778560277d67c9ae799386f8cd0891bb68a5c7` | reused_verified |
| omnidocbench | `data/raw/omnidocbench/revision_aa1ee96d106d/images/jiaocaineedrop_jiaocai_needrop_en_3458.jpg` | 241556 | `26fade75cca8ea0d3c697b9cfbe508b984c6ccc48fb749e0ee3481b824715ba4` | reused_verified |
| omnidocbench | `data/raw/omnidocbench/revision_aa1ee96d106d/images/page-8e2f7ce3-83c4-4977-b6dc-278394c4bd64.png` | 546469 | `8de82882bab67331ab537ece2c3c16e2661b5308c27753b9772a3343349542b3` | reused_verified |
| omnidocbench | `data/raw/omnidocbench/revision_aa1ee96d106d/images/docstructbench_dianzishu_zhongwenzaixian-o.O-63710614.pdf_149.jpg` | 569173 | `9ac1a0fcd4929593d911731d45098444f905d97da9ed16ec2f8718c36f052ff1` | reused_verified |
| omnidocbench | `data/raw/omnidocbench/revision_aa1ee96d106d/images/newspaper_5e266dfd9c498cab274e12a7b4a75755_3.jpg` | 897495 | `f071e233c34208af408742f801bbcf936140de1794778804fea8cfbeddb4bc34` | reused_verified |
| omnidocbench | `data/raw/omnidocbench/revision_aa1ee96d106d/images/notes_f7f010b78016aeebd76e56d9283eb67f_112.jpg` | 304693 | `f861a48277059d82d1f59ccf5c294bc2f083a0f1c58215171c03adb0bd682bf6` | reused_verified |
| omnidocbench | `data/raw/omnidocbench/revision_aa1ee96d106d/images/yanbaopptmerge_7c6e8be0695a66c716176c95257a76e940f7d08d8227b37e9ee47142eca6b448.pdf_5.jpg` | 429649 | `4749b09e7401391f8385a794d1fd19103b4fc60200dd9ec1318f51e3bb443a02` | reused_verified |
| omnidocbench | `data/raw/omnidocbench/revision_aa1ee96d106d/images/yanbaopptmerge_yanbaoPPT_3150.jpg` | 249142 | `2b0fbf4137d631a57b841697818b7666bcc58adbc641c72af2ced14f0b4940eb` | reused_verified |
| omnidocbench | `data/raw/omnidocbench/revision_aa1ee96d106d/images/docstructbench_llm-raw-scihub-o.O-s0167-8655%2801%2900019-8.pdf_10.jpg` | 619688 | `ddcd104f259ef38dc7a122cbc8e06c838061dab85e2a1438b0a200d77780ac9c` | reused_verified |
| omnidocbench | `data/raw/omnidocbench/revision_aa1ee96d106d/images/yanbaor2_b2f600a88fc341bdd0b2b58b8bd4b0ab448277b06e167aa879b838e8139db19d.pdf_17.jpg` | 302841 | `5631b4d2a791ec2c8f4ce8eed866e19af2dceb48f7019d78213fc012448f982d` | reused_verified |
| omnidocbench | `data/raw/omnidocbench/revision_aa1ee96d106d/images/jiaocaineedrop_jiaocai_needrop_en_1826.jpg` | 333537 | `717084dd38444c7452f340f61fc814f5770244f31ffb8d5806f5968bd62bab1f` | reused_verified |
| omnidocbench | `data/raw/omnidocbench/revision_aa1ee96d106d/images/jiaocaineedrop_jiaocai_needrop_en_2680.jpg` | 236556 | `dc2af57f489b1f61081d35621fd5ce71d0c8092388534a68783ebace08632d31` | reused_verified |
| omnidocbench | `data/raw/omnidocbench/revision_aa1ee96d106d/images/page-dad79c54-8125-4927-9988-ee1d2a139d7b.png` | 2831558 | `e604a10cc9e6ca8a466c0c73dd09fcc430aa6eca006ae9215822534eefceb782` | reused_verified |
| omnidocbench | `data/raw/omnidocbench/revision_aa1ee96d106d/images/yanbaor2_323ab38d3b3b9a44837779e3c7b4a2f7088d9e0eb6c966d4d596faf6c01011a6.pdf_2.jpg` | 189042 | `291236345ed095ea57c912f234c09c84dd07d1ea965184f48ae1ea08ace19d9c` | reused_verified |
| omnidocbench | `data/raw/omnidocbench/revision_aa1ee96d106d/images/newspaper_d6cd76e5afe881630173bd4921531a4b_1.jpg` | 2167329 | `22b208eaf6703c9762cc031f45046e7209fe6475f905a62988abf69e068d7219` | reused_verified |
| omnidocbench | `data/raw/omnidocbench/revision_aa1ee96d106d/images/notes_1ba14cb325bc448f7201b20502ecf2b5_82.jpg` | 298137 | `417a91e975a6b02396de9831cd8aa384135ab526ac89f3c5eefa3593d3309727` | reused_verified |
| omnidocbench | `data/raw/omnidocbench/revision_aa1ee96d106d/images/page-3f872a77-3faf-47d6-8574-bd2e5806ff98.png` | 360524 | `fd18575d7293add5d001005aa5cf2b1b876f9d62c84b0b7aa87cb9802adbbc35` | reused_verified |
| omnidocbench | `data/raw/omnidocbench/revision_aa1ee96d106d/images/yanbaopptmerge_yanbaoPPT_4050.jpg` | 538459 | `b8a1cabfc4e1ba1a4f0c5a0d415ec9b34348a3461a8981ac2c8faf53a2c12fb2` | reused_verified |
| omnidocbench | `data/raw/omnidocbench/revision_aa1ee96d106d/images/page-0b011030-84e4-49e3-adfb-437c96b9947d.png` | 487356 | `34c1fe20597fd1f6a59eca845e70ab4c11ddccd33d01265ad6365996f1335b5e` | reused_verified |
| omnidocbench | `data/raw/omnidocbench/revision_aa1ee96d106d/images/yanbaor2_yanbaoPPT_3074.jpg` | 252874 | `d879ff146a9c6417418e0ac67c84790959c6f95ddd8f20e998bfe17bc0282326` | reused_verified |
| omnidocbench | `data/raw/omnidocbench/revision_aa1ee96d106d/images/page-1c08a4a2-8163-44d3-93f0-9449457dbba3.png` | 356953 | `97fc76cf409a29ab16b755ecdbc717b762491f88d1d5a380e432a79bb15fc006` | reused_verified |
| omnidocbench | `data/raw/omnidocbench/revision_aa1ee96d106d/images/exam_paper_en-file-putnam-archive_2015_Problems_2015_page_001.png` | 360916 | `6d5ec98945db887e128c11a45e601e7934ffe6ff7c1d071049e731dd0a4bca56` | reused_verified |
| omnidocbench | `data/raw/omnidocbench/revision_aa1ee96d106d/images/page-942ac90d-4704-43f3-9286-719c7be9e655.png` | 780265 | `73d6248eceac4dd6218e22237082ced988dd1fd46d917b1b87f721ce86971048` | reused_verified |
| omnidocbench | `data/raw/omnidocbench/revision_aa1ee96d106d/images/yanbaor2_yanbaoPPT_5627.jpg` | 266239 | `28b7489faa828a68e3fa5fb13509cf83b2125c8bf64f7d07634ae93011589ea9` | reused_verified |
| omnidocbench | `data/raw/omnidocbench/revision_aa1ee96d106d/images/newspaper_fe5ed29024932fad071afc53807b16ba_5.jpg` | 822557 | `6d820381405635278c2ab73d4e11052439d4be6d4d98764dcbb8ff4a7ec7a782` | reused_verified |
| omnidocbench | `data/raw/omnidocbench/revision_aa1ee96d106d/images/notes_1ba14cb325bc448f7201b20502ecf2b5_52.jpg` | 193625 | `ab2769dac4013ca2ed8aa91457ed549d6695c6c79fc87645a312d6f7792c41a2` | reused_verified |
| omnidocbench | `data/raw/omnidocbench/revision_aa1ee96d106d/images/eastmoney_c1c12db90c6ecfae16a8eafa49caecfbc0e5f5654140320fe127f7c09bde96c9.pdf_1.jpg` | 498058 | `16f1a8b1d3facb16f91314070c3f89b4b94d235fb18a553bba4a20e7ca75bdd5` | reused_verified |
| vectara_open_ragbench | `data/raw/vectara_open_ragbench/revision_63f6b052ff83/pdf/arxiv/corpus/2401.02564v2.json` | 1262995 | `345e6ca886bfa9a85511adfe1f9ea29c179107f3f7731e511fa3eddb7e86686f` | downloaded_verified |
| vectara_open_ragbench | `data/raw/vectara_open_ragbench/revision_63f6b052ff83/pdf/arxiv/corpus/2401.03305v2.json` | 821401 | `07ce9be7666a1fd53748db2428354df667c11a7e56161656f11df0582441826d` | downloaded_verified |
| vectara_open_ragbench | `data/raw/vectara_open_ragbench/revision_63f6b052ff83/pdf/arxiv/corpus/2401.06959v2.json` | 615892 | `dc8f7e6123e6e4a2db16e11725971410ca6bbe6cefbc8e2995678ef2ce8d8d6d` | downloaded_verified |
| vectara_open_ragbench | `data/raw/vectara_open_ragbench/revision_63f6b052ff83/pdf/arxiv/corpus/2401.07294v4.json` | 752338 | `1fa166e7176e9a8079ed308c52ee3f8e679451ff4b7dbeb497682c1f22f010a8` | downloaded_verified |
| vectara_open_ragbench | `data/raw/vectara_open_ragbench/revision_63f6b052ff83/pdf/arxiv/corpus/2401.14085v2.json` | 578786 | `f275c6f9f49b0bba020097d0d4b57132e59e09701df491475ee7ab615b36f69c` | downloaded_verified |
| vectara_open_ragbench | `data/raw/vectara_open_ragbench/revision_63f6b052ff83/pdf/arxiv/corpus/2401.17469v2.json` | 650513 | `3a65c9a2010214cd5e3bf7aa7202b6353cedd6be66fc6ba32c37916cd9cf823a` | downloaded_verified |
| vectara_open_ragbench | `data/raw/vectara_open_ragbench/revision_63f6b052ff83/pdf/arxiv/corpus/2403.05373v2.json` | 1552311 | `0dbe8501bfa2d36dd143f95738b75d0d54ddce576d47bb0054c07ee5f254e982` | downloaded_verified |
| vectara_open_ragbench | `data/raw/vectara_open_ragbench/revision_63f6b052ff83/pdf/arxiv/corpus/2403.05412v2.json` | 38583 | `4a13e465497072f22fda3f53ed303888a1bc39b067ed15aaea850c5738a3da55` | downloaded_verified |
| vectara_open_ragbench | `data/raw/vectara_open_ragbench/revision_63f6b052ff83/pdf/arxiv/corpus/2403.06613v3.json` | 117686 | `2c5b154fda410ec97d06765d1d2942a0c0cf8993de16992f572c4f3d73485dce` | downloaded_verified |
| vectara_open_ragbench | `data/raw/vectara_open_ragbench/revision_63f6b052ff83/pdf/arxiv/corpus/2403.11010v3.json` | 434502 | `e09ee2be11b5416c8e7869abd6c2db755c100e0a408e6d3e080b8b6b0be21020` | downloaded_verified |
| vectara_open_ragbench | `data/raw/vectara_open_ragbench/revision_63f6b052ff83/pdf/arxiv/corpus/2403.11030v3.json` | 126638 | `d2ad40fd373e8e012857d7ea3357bb49459225d3da6cb8017cc866dfbe96ea44` | downloaded_verified |
| vectara_open_ragbench | `data/raw/vectara_open_ragbench/revision_63f6b052ff83/pdf/arxiv/corpus/2403.13015v2.json` | 698846 | `f6ac6e5284d34385ed483746fab163ac9426ff06c76fa464da2eafea3d770978` | downloaded_verified |
| vectara_open_ragbench | `data/raw/vectara_open_ragbench/revision_63f6b052ff83/pdf/arxiv/corpus/2403.20331v2.json` | 6234082 | `bbfe1fa71483e1450209931f4e14defc9e438276c597c7fff0213679d2963e24` | downloaded_verified |
| vectara_open_ragbench | `data/raw/vectara_open_ragbench/revision_63f6b052ff83/pdf/arxiv/corpus/2404.00822v2.json` | 438614 | `f60e74052625068a78b623688aec2c45e116b32957545942c757650e83dac73a` | downloaded_verified |
| vectara_open_ragbench | `data/raw/vectara_open_ragbench/revision_63f6b052ff83/pdf/arxiv/corpus/2404.09796v2.json` | 216002 | `ec109bc0a576af1940bae6417bd7f309bd022ab0a2ec57a83e91488363dabbef` | downloaded_verified |
| vectara_open_ragbench | `data/raw/vectara_open_ragbench/revision_63f6b052ff83/pdf/arxiv/corpus/2404.14603v2.json` | 474158 | `c1e709bfea2ea4c74116888907ada0d8e921ef229fa8acda27ad74717843cd5d` | downloaded_verified |
| vectara_open_ragbench | `data/raw/vectara_open_ragbench/revision_63f6b052ff83/pdf/arxiv/corpus/2404.18137v2.json` | 186256 | `b9e20be77eb3d18c984483e12e2af70c594fbe35b5eb08a65580b90bf5b6209a` | downloaded_verified |
| vectara_open_ragbench | `data/raw/vectara_open_ragbench/revision_63f6b052ff83/pdf/arxiv/corpus/2404.19707v4.json` | 1031926 | `2adcec1d93917ef8fde07d320933c2dabff7fddbcc0f582c235524510efae846` | downloaded_verified |
| vectara_open_ragbench | `data/raw/vectara_open_ragbench/revision_63f6b052ff83/pdf/arxiv/corpus/2405.07102v4.json` | 4546098 | `4d4e0bf78f7a50893c7eb74e8ba7a7b9ba73b353849d781f075302daac57bfc7` | downloaded_verified |
| vectara_open_ragbench | `data/raw/vectara_open_ragbench/revision_63f6b052ff83/pdf/arxiv/corpus/2405.12292v3.json` | 1455100 | `36cfdcd316db31fc104d6b7353ee0af7dc53d75be1285f6d53ee4e24c55b5b9a` | downloaded_verified |
| vectara_open_ragbench | `data/raw/vectara_open_ragbench/revision_63f6b052ff83/pdf/arxiv/corpus/2405.18521v2.json` | 239942 | `4c709e5b13d236591cf62eb78edc7fb371d7f4642433c536cfb886612a0f7433` | downloaded_verified |
| vectara_open_ragbench | `data/raw/vectara_open_ragbench/revision_63f6b052ff83/pdf/arxiv/corpus/2405.20415v3.json` | 1077553 | `72618bf019fa5eec2aa63048b6399c74f8f030812ac7b8776cd9002b41e31aa9` | downloaded_verified |
| vectara_open_ragbench | `data/raw/vectara_open_ragbench/revision_63f6b052ff83/pdf/arxiv/corpus/2405.20936v5.json` | 2027858 | `094a7f2d4f8625212792fd2e3ff37c6a81504046f8262e023b9ea28be3f3e257` | downloaded_verified |
| vectara_open_ragbench | `data/raw/vectara_open_ragbench/revision_63f6b052ff83/pdf/arxiv/corpus/2406.04928v3.json` | 531639 | `9f39bf14619ce074e649752bf752f88831052bfa807555805a2045935d3bcdfc` | downloaded_verified |
| vectara_open_ragbench | `data/raw/vectara_open_ragbench/revision_63f6b052ff83/pdf/arxiv/corpus/2406.07726v3.json` | 112530 | `d6ae5c4d9477e39913111941c76f407987e74dce1733d2ce70f5334864f27eb1` | downloaded_verified |
| vectara_open_ragbench | `data/raw/vectara_open_ragbench/revision_63f6b052ff83/pdf/arxiv/corpus/2406.09983v2.json` | 3156790 | `a5de47aacab090ae671b07dcd499c9ff925e17b782ec98ca6f2c4895c762dec7` | downloaded_verified |
| vectara_open_ragbench | `data/raw/vectara_open_ragbench/revision_63f6b052ff83/pdf/arxiv/corpus/2406.10343v4.json` | 201459 | `1053b1433fcbec7776a43a4e62ea1dd84436411a4e93fc2969be3e6e6f6546db` | downloaded_verified |
| vectara_open_ragbench | `data/raw/vectara_open_ragbench/revision_63f6b052ff83/pdf/arxiv/corpus/2406.11917v2.json` | 1609813 | `1d1ccd7243d61b2aece6f9342ad5949148103d43bcf4fedeaff3cdfeecbb5d91` | downloaded_verified |
| vectara_open_ragbench | `data/raw/vectara_open_ragbench/revision_63f6b052ff83/pdf/arxiv/corpus/2406.13337v3.json` | 349475 | `46e30f5cc5943da4e4bce0581e429dc98405f2ddbc77581dfc791648ef78c8ef` | downloaded_verified |
| vectara_open_ragbench | `data/raw/vectara_open_ragbench/revision_63f6b052ff83/pdf/arxiv/corpus/2406.13839v2.json` | 1609890 | `85866dc3e555b2b874b1999351d1af6f23281136737629f0091cabefa08b7d11` | downloaded_verified |
| vectara_open_ragbench | `data/raw/vectara_open_ragbench/revision_63f6b052ff83/pdf/arxiv/corpus/2406.15341v3.json` | 442421 | `ff38632c04ac0fcc89adac21b85524c4d59fb21f0dacf07e6a845627ea26d6c0` | downloaded_verified |
| vectara_open_ragbench | `data/raw/vectara_open_ragbench/revision_63f6b052ff83/pdf/arxiv/corpus/2407.09711v4.json` | 306206 | `0ca80d2c0cfc8fa0bac41d4487ecd7d36d368a7f38007a8db88467e2ba80d3a5` | downloaded_verified |
| vectara_open_ragbench | `data/raw/vectara_open_ragbench/revision_63f6b052ff83/pdf/arxiv/corpus/2407.13314v3.json` | 929011 | `10a930d960b17c893072f7ecfe8387fa951c7bead3a9a984121a2cab17e4f895` | downloaded_verified |
| vectara_open_ragbench | `data/raw/vectara_open_ragbench/revision_63f6b052ff83/pdf/arxiv/corpus/2407.14986v2.json` | 2059784 | `cf4ef2420fdee81f907f934786ba9c2d9d7f53f20f97e89784328177be5c6833` | downloaded_verified |
| vectara_open_ragbench | `data/raw/vectara_open_ragbench/revision_63f6b052ff83/pdf/arxiv/corpus/2407.16566v5.json` | 630355 | `e00be326429d13de1a1454ee656e727f5a9229756548353b3c6060fb5471e269` | downloaded_verified |
| vectara_open_ragbench | `data/raw/vectara_open_ragbench/revision_63f6b052ff83/pdf/arxiv/corpus/2407.17401v3.json` | 522122 | `556ed61250e0318275335b13ccf58d761a489edc278c774372164e55000fce47` | downloaded_verified |
| vectara_open_ragbench | `data/raw/vectara_open_ragbench/revision_63f6b052ff83/pdf/arxiv/corpus/2408.01242v3.json` | 2678753 | `023fcc402d307de42900e5002999d073f9502a112c2ec6a93d5f9e4c8631f2e3` | downloaded_verified |
| vectara_open_ragbench | `data/raw/vectara_open_ragbench/revision_63f6b052ff83/pdf/arxiv/corpus/2408.03820v2.json` | 943724 | `449a0b5829e43f59aab4704ac301f9c6f3a60358a9fffb35d1869f5e9297ae1c` | downloaded_verified |
| vectara_open_ragbench | `data/raw/vectara_open_ragbench/revision_63f6b052ff83/pdf/arxiv/corpus/2408.05109v4.json` | 1339101 | `68b9603bb54a9d815e5a7448a828ef102e87948a6e137835cbd6b56a1a3afd7f` | downloaded_verified |
| vectara_open_ragbench | `data/raw/vectara_open_ragbench/revision_63f6b052ff83/pdf/arxiv/corpus/2408.07618v3.json` | 1391671 | `d4b8eb734633fe6d762f48490a06ca1add04436ab7536e647fdbfcb6f06be867` | downloaded_verified |
| vectara_open_ragbench | `data/raw/vectara_open_ragbench/revision_63f6b052ff83/pdf/arxiv/corpus/2408.11915v2.json` | 868868 | `e05b14f488c4a65120f6592b2798b6fb5687a95dc853616ccf27b9aba03ab5d0` | downloaded_verified |
| vectara_open_ragbench | `data/raw/vectara_open_ragbench/revision_63f6b052ff83/pdf/arxiv/corpus/2408.13230v2.json` | 1758046 | `139d2ca6f007ec0c57ea0a530b62d522cb3a040eaef68c99c7d01ead91a17f32` | downloaded_verified |
| vectara_open_ragbench | `data/raw/vectara_open_ragbench/revision_63f6b052ff83/pdf/arxiv/corpus/2408.14335v2.json` | 1306494 | `f16dc4d3f9f35c2c2b89000368db8aca031485af625a59855e2e64daeb99d831` | downloaded_verified |
| vectara_open_ragbench | `data/raw/vectara_open_ragbench/revision_63f6b052ff83/pdf/arxiv/corpus/2408.14507v2.json` | 634187 | `15a854e1ab105fb91b301cc75c13c79a741e9acfe87e1300f290f413e656d9b4` | downloaded_verified |
| vectara_open_ragbench | `data/raw/vectara_open_ragbench/revision_63f6b052ff83/pdf/arxiv/corpus/2408.17188v2.json` | 200247 | `f7683830f22392c4616dc51a029f42d231cca02e2c6f444a2ac024ccb0e49e7c` | downloaded_verified |
| vectara_open_ragbench | `data/raw/vectara_open_ragbench/revision_63f6b052ff83/pdf/arxiv/corpus/2409.02275v2.json` | 1164932 | `dada5248dae1dc1cb28725dd31e9e60dee83432bd0f32d8487237994a489d746` | downloaded_verified |
| vectara_open_ragbench | `data/raw/vectara_open_ragbench/revision_63f6b052ff83/pdf/arxiv/corpus/2409.02293v3.json` | 1428110 | `e6810a061f1ac485a6edc13e9f9e3a17de73096de1346790b17321c24188d6ca` | downloaded_verified |
| vectara_open_ragbench | `data/raw/vectara_open_ragbench/revision_63f6b052ff83/pdf/arxiv/corpus/2409.02772v2.json` | 1728726 | `69f4db2eee3995a72af4a8192b07d74cb82e636f7182701b40be3af08b3a8948` | downloaded_verified |
| vectara_open_ragbench | `data/raw/vectara_open_ragbench/revision_63f6b052ff83/pdf/arxiv/corpus/2409.07413v5.json` | 1706686 | `e14c43ada7579ac235bc6e23ef4c47945e6da0200a913ef27b7cfce4d174a379` | downloaded_verified |
| vectara_open_ragbench | `data/raw/vectara_open_ragbench/revision_63f6b052ff83/pdf/arxiv/corpus/2409.07486v2.json` | 1742687 | `a8457ebc90136b81e6653b38c060d18a8b28bff13b793fc4372413242dc5ea96` | downloaded_verified |
| vectara_open_ragbench | `data/raw/vectara_open_ragbench/revision_63f6b052ff83/pdf/arxiv/corpus/2409.08951v2.json` | 166445 | `8e387da02a1677bb23ebe164b90b7be9588d329e46aeab5caed24772923c0fed` | downloaded_verified |
| vectara_open_ragbench | `data/raw/vectara_open_ragbench/revision_63f6b052ff83/pdf/arxiv/corpus/2409.11339v2.json` | 336526 | `a8e6362e7e49fa73c9aa77498590c8481bd59f8d46dd81fc7fa385720856dfcf` | downloaded_verified |
| vectara_open_ragbench | `data/raw/vectara_open_ragbench/revision_63f6b052ff83/pdf/arxiv/corpus/2409.12237v2.json` | 456649 | `0debe7dafde675753e02a3907f1e635026ef4f38560d54f526d40e499fe984a7` | downloaded_verified |
| vectara_open_ragbench | `data/raw/vectara_open_ragbench/revision_63f6b052ff83/pdf/arxiv/corpus/2409.15621v2.json` | 2115110 | `7b5af3908e79434f2a607412f502bb1cc1c6857ad8bd900455f081ede1dc3613` | downloaded_verified |
| vectara_open_ragbench | `data/raw/vectara_open_ragbench/revision_63f6b052ff83/pdf/arxiv/corpus/2410.00908v2.json` | 1177505 | `c8874eb1586405d0d6f58ae7c1ff121187928dd447ac2be25391e6a5510b7895` | downloaded_verified |
| vectara_open_ragbench | `data/raw/vectara_open_ragbench/revision_63f6b052ff83/pdf/arxiv/corpus/2410.01862v2.json` | 358876 | `ed19d400798d67eac98c4d956bef2b608932cd7d9f0dc47a5a70f6a6a52bb73f` | downloaded_verified |
| vectara_open_ragbench | `data/raw/vectara_open_ragbench/revision_63f6b052ff83/pdf/arxiv/corpus/2410.01890v2.json` | 64148 | `02cff96e79af50bad39c6d210ab9ea08842d5e1b6845f9fb9dfca0c33ec2291f` | downloaded_verified |
| vectara_open_ragbench | `data/raw/vectara_open_ragbench/revision_63f6b052ff83/pdf/arxiv/corpus/2410.05454v2.json` | 1347672 | `d83c8fac455a62b84ce88bb43a91e8651dcd74aaee3bb450b9587519f1a9d1fc` | downloaded_verified |
| vectara_open_ragbench | `data/raw/vectara_open_ragbench/revision_63f6b052ff83/pdf/arxiv/corpus/2410.05459v2.json` | 1959183 | `47f7922e4be8b94e6347e1b942afa7a8bcc386e6a9b39f27e57fc78648c45125` | downloaded_verified |
| vectara_open_ragbench | `data/raw/vectara_open_ragbench/revision_63f6b052ff83/pdf/arxiv/corpus/2410.08143v2.json` | 228499 | `fba3da95f4036a8b61167625bd7db729bf03fff124afefd519bffd80ec2fb2fd` | downloaded_verified |
| vectara_open_ragbench | `data/raw/vectara_open_ragbench/revision_63f6b052ff83/pdf/arxiv/corpus/2410.08147v8.json` | 343077 | `217826aa733ae710244667c48a59f0559629fabcc2e1372205aaaa4d63e84721` | downloaded_verified |
| vectara_open_ragbench | `data/raw/vectara_open_ragbench/revision_63f6b052ff83/pdf/arxiv/corpus/2410.11034v2.json` | 1152176 | `12cc28be81dec78f6c38b335b079e1636abf6279132af19d0d5c94d1627a9c3f` | downloaded_verified |
| vectara_open_ragbench | `data/raw/vectara_open_ragbench/revision_63f6b052ff83/pdf/arxiv/corpus/2410.11399v2.json` | 222748 | `5ed0aac409b008fd0ffa93b97416fc6736a6e1956acd41914430ff447bccc00e` | downloaded_verified |
| vectara_open_ragbench | `data/raw/vectara_open_ragbench/revision_63f6b052ff83/pdf/arxiv/corpus/2410.11712v2.json` | 2968547 | `997f2f575330dda732810a6f8da398234327c8b647d0dc2f4954f66509d29b68` | downloaded_verified |
| vectara_open_ragbench | `data/raw/vectara_open_ragbench/revision_63f6b052ff83/pdf/arxiv/corpus/2410.12036v2.json` | 756380 | `e0b703bd25bffec9ba0eeb6fd732fc8f8447178cea3f5012c41bc1c51419dc2c` | downloaded_verified |
| vectara_open_ragbench | `data/raw/vectara_open_ragbench/revision_63f6b052ff83/pdf/arxiv/corpus/2410.14317v2.json` | 105667 | `7363828a46f0ef9ac1482e32636624af4da755ca58095ee5172da7405bff3ebf` | downloaded_verified |
| vectara_open_ragbench | `data/raw/vectara_open_ragbench/revision_63f6b052ff83/pdf/arxiv/corpus/2410.17420v2.json` | 766918 | `a0a5edc27a9610a202a299e1d6f31551a0dfa4aae0abb61799f538d17fc71e2d` | downloaded_verified |
| vectara_open_ragbench | `data/raw/vectara_open_ragbench/revision_63f6b052ff83/pdf/arxiv/corpus/2410.20267v2.json` | 609514 | `8c0f54e6fbccb108c493ba65e62c8fe1f38cd8e7488f25c08295715c4ffd8d22` | downloaded_verified |
| vectara_open_ragbench | `data/raw/vectara_open_ragbench/revision_63f6b052ff83/pdf/arxiv/corpus/2410.20982v2.json` | 519561 | `e6cc35e030b6ce9da621be86558737e7783c5a60c4a591170dddbc0ee4410bd3` | downloaded_verified |
| vectara_open_ragbench | `data/raw/vectara_open_ragbench/revision_63f6b052ff83/pdf/arxiv/corpus/2411.00296v4.json` | 29174 | `b5cfd0d148dff47e47012c6ee58248f70866a1decbcb406888f47d03bd114bd2` | downloaded_verified |
| vectara_open_ragbench | `data/raw/vectara_open_ragbench/revision_63f6b052ff83/pdf/arxiv/corpus/2411.03309v2.json` | 457774 | `bad63b218a765a7c7247f4610f443794d705da844ea5ab2ad79be488e8329675` | downloaded_verified |
| vectara_open_ragbench | `data/raw/vectara_open_ragbench/revision_63f6b052ff83/pdf/arxiv/corpus/2411.05391v4.json` | 17457 | `66523dd279ab9a6532f925c8f7091aa9fa58e2f9ca324cd34ccd9d05779ec917` | downloaded_verified |
| vectara_open_ragbench | `data/raw/vectara_open_ragbench/revision_63f6b052ff83/pdf/arxiv/corpus/2411.05803v4.json` | 931950 | `29427356f9430dc495c6b84b4e3f1c6ed8966541ca326d8dd34590dad5ebd426` | downloaded_verified |
| vectara_open_ragbench | `data/raw/vectara_open_ragbench/revision_63f6b052ff83/pdf/arxiv/corpus/2411.06875v3.json` | 1414662 | `f05842d0c21158643e465825e9fa48f0861f4d9b590031f1016be294681f55c4` | downloaded_verified |
| vectara_open_ragbench | `data/raw/vectara_open_ragbench/revision_63f6b052ff83/pdf/arxiv/corpus/2411.07216v2.json` | 2118126 | `902c8ca16f368f32dea416196f0365e6c0382a60ddb2f69e4542bb13c5981103` | downloaded_verified |
| vectara_open_ragbench | `data/raw/vectara_open_ragbench/revision_63f6b052ff83/pdf/arxiv/corpus/2411.09808v3.json` | 124793 | `e212ab675725de67454e31883359eadafa17aeb03fa60090346b394699abde5e` | downloaded_verified |
| vectara_open_ragbench | `data/raw/vectara_open_ragbench/revision_63f6b052ff83/pdf/arxiv/corpus/2411.11402v4.json` | 557668 | `7e84fbd5f2c5ed1a7efdb7158812ddd7652a5be269fa1d95d11c1e563e9e7c61` | downloaded_verified |
| vectara_open_ragbench | `data/raw/vectara_open_ragbench/revision_63f6b052ff83/pdf/arxiv/corpus/2411.11853v3.json` | 1286283 | `0ac6b694eb5ccfa53f6d226bd53874b747cc3ecbb47839f53ff32dd9e311520e` | downloaded_verified |
| vectara_open_ragbench | `data/raw/vectara_open_ragbench/revision_63f6b052ff83/pdf/arxiv/corpus/2411.12375v3.json` | 615498 | `ae619790e3a68065303a9fb74667bca4abd6d74fa9f188ed498de9baaef00dc9` | downloaded_verified |
| vectara_open_ragbench | `data/raw/vectara_open_ragbench/revision_63f6b052ff83/pdf/arxiv/corpus/2411.12860v4.json` | 148056 | `18c514a1806b4e43495a864638173172f560f99cf7c9309a2569484913b838af` | downloaded_verified |
| vectara_open_ragbench | `data/raw/vectara_open_ragbench/revision_63f6b052ff83/pdf/arxiv/corpus/2411.16245v2.json` | 265465 | `462bdcae5fd523b6b07d8e1f74a2ac0502c9cdf322085da8dc14d25fb289ac52` | downloaded_verified |
| vectara_open_ragbench | `data/raw/vectara_open_ragbench/revision_63f6b052ff83/pdf/arxiv/corpus/2411.17165v2.json` | 146865 | `6c72d30ae0cc535be7dd5ebb5d31238151384c683dd095c735532e882f992c48` | downloaded_verified |
| vectara_open_ragbench | `data/raw/vectara_open_ragbench/revision_63f6b052ff83/pdf/arxiv/corpus/2411.17395v2.json` | 298030 | `16cd514ed2f9c2ee844102b42fe162425614e4ce03363f906ea1c65447819d1a` | downloaded_verified |
| vectara_open_ragbench | `data/raw/vectara_open_ragbench/revision_63f6b052ff83/pdf/arxiv/corpus/2411.18086v2.json` | 369307 | `63ac850ceaf465c6f50bcef6e4d127a1d956be2ad9a5d6f6c2f04e9ffd9fbd5a` | downloaded_verified |
| vectara_open_ragbench | `data/raw/vectara_open_ragbench/revision_63f6b052ff83/pdf/arxiv/corpus/2411.18481v2.json` | 2025988 | `de3bf182fb048a901914456b52fdf8f41df2fabe3eb48d3f67d4c381ba659fd5` | downloaded_verified |
| vectara_open_ragbench | `data/raw/vectara_open_ragbench/revision_63f6b052ff83/pdf/arxiv/corpus/2411.18627v2.json` | 1138216 | `e80172a6d591e91a7b3f232a417151992703890bae18e8f650cce83ccb4ca36b` | downloaded_verified |
| vectara_open_ragbench | `data/raw/vectara_open_ragbench/revision_63f6b052ff83/pdf/arxiv/corpus/2411.19887v2.json` | 122224 | `2fc6e229bf11b049ba5d281742fb711d1fb77c7128b1186619a9734ee5f07992` | downloaded_verified |
| vectara_open_ragbench | `data/raw/vectara_open_ragbench/revision_63f6b052ff83/pdf/arxiv/corpus/2412.00710v2.json` | 85456 | `c0bc202738b3eb62dda938f1308e9924be50f313e8f531c55908d1baa11975da` | downloaded_verified |
| vectara_open_ragbench | `data/raw/vectara_open_ragbench/revision_63f6b052ff83/pdf/arxiv/corpus/2412.04468v2.json` | 993232 | `5e9e62557d7d98f1669e864ad3ff684a612402b209dc5e1559505fe350135632` | downloaded_verified |
| vectara_open_ragbench | `data/raw/vectara_open_ragbench/revision_63f6b052ff83/pdf/arxiv/corpus/2412.05495v6.json` | 193246 | `cd9d395777df517ee0aaf14e92e9a8281182d1e414946e811ca52de1dd15a052` | downloaded_verified |
| vectara_open_ragbench | `data/raw/vectara_open_ragbench/revision_63f6b052ff83/pdf/arxiv/corpus/2412.06343v3.json` | 616469 | `47b61e28a49363e131c703e2bc03a4c979146df01fc7fb2e12d7b7c8cdb9132d` | downloaded_verified |
| vectara_open_ragbench | `data/raw/vectara_open_ragbench/revision_63f6b052ff83/pdf/arxiv/corpus/2412.06611v2.json` | 775718 | `ad2abde793e90009c1c7c69348e0fc3d20f6bac1ff95353eb05d7346b4712047` | downloaded_verified |
| vectara_open_ragbench | `data/raw/vectara_open_ragbench/revision_63f6b052ff83/pdf/arxiv/corpus/2412.08070v2.json` | 571305 | `fe8c01d647d27eb8e1bf2f10cb1a5b320b845f989e95544823fe737849548854` | downloaded_verified |
| vectara_open_ragbench | `data/raw/vectara_open_ragbench/revision_63f6b052ff83/pdf/arxiv/corpus/2412.10128v2.json` | 220343 | `029863687e84a4533e80d2ed7055ea7abe4e63d4a4399b13e2a3ec29a034917b` | downloaded_verified |
| vectara_open_ragbench | `data/raw/vectara_open_ragbench/revision_63f6b052ff83/pdf/arxiv/corpus/2412.11130v5.json` | 464408 | `090830b518f380701da86ee02ad81d54cfef191152416c56cd327d2bccaf388b` | downloaded_verified |
| vectara_open_ragbench | `data/raw/vectara_open_ragbench/revision_63f6b052ff83/pdf/arxiv/corpus/2412.11336v3.json` | 1226590 | `937a12f08da8a86d25cd5b7670553e2ecca3b7767f906349954b3076d0af1df8` | downloaded_verified |
| vectara_open_ragbench | `data/raw/vectara_open_ragbench/revision_63f6b052ff83/pdf/arxiv/corpus/2412.11338v2.json` | 1328463 | `9df068a8a99c795811e00a1014a69c4c21d10d5c84d23ae9d8652bc4a177be6c` | downloaded_verified |
| vectara_open_ragbench | `data/raw/vectara_open_ragbench/revision_63f6b052ff83/pdf/arxiv/corpus/2412.14918v3.json` | 1297921 | `9f7fc955e55bb6082c6106f0abc25e09d74697872d2b79f82bb1e0e8990c8858` | downloaded_verified |
| vectara_open_ragbench | `data/raw/vectara_open_ragbench/revision_63f6b052ff83/pdf/arxiv/corpus/2412.17119v3.json` | 206644 | `d875a5fae9f74687a0054881a85976d9b13ade4600bb4b6e227a7efe152b5c32` | downloaded_verified |
| vectara_open_ragbench | `data/raw/vectara_open_ragbench/revision_63f6b052ff83/pdf/arxiv/corpus/2412.19754v3.json` | 2288723 | `e8d84b8d34239ea582aac0770d88890dfc89896d625574c5c3c35d4d805010cd` | downloaded_verified |
| vectara_open_ragbench | `data/raw/vectara_open_ragbench/revision_63f6b052ff83/pdf/arxiv/corpus/2412.14836v3.json` | 222610 | `dfc8199379e39be0e70cc8a90fa11b17881be35798ce95df907f314a76657241` | downloaded_verified |
| vectara_open_ragbench | `data/raw/vectara_open_ragbench/revision_63f6b052ff83/pdf/arxiv/corpus/2411.05601v2.json` | 195714 | `878770b1fd2a85b0b781e171c8205db801c516ae2242d04f8c599035b43434af` | downloaded_verified |
| vectara_open_ragbench | `data/raw/vectara_open_ragbench/revision_63f6b052ff83/pdf/arxiv/corpus/2411.13579v1.json` | 143856 | `173bbf4e33fff7103c1f864d715ecf7adb61fbf4bc0293ec706cde79e5774c9f` | downloaded_verified |
| vectara_open_ragbench | `data/raw/vectara_open_ragbench/revision_63f6b052ff83/pdf/arxiv/corpus/2412.07042v1.json` | 443732 | `77d6c8a02cf3dca05796798835ac07ffd12e35a655df7f6e209ae0232455f14e` | downloaded_verified |
| vectara_open_ragbench | `data/raw/vectara_open_ragbench/revision_63f6b052ff83/pdf/arxiv/corpus/2409.20319v2.json` | 418606 | `5af108f5f3996f779af0868887dce554d9d3cce7608f1a1070e535ac5e37b18c` | downloaded_verified |
| vectara_open_ragbench | `data/raw/vectara_open_ragbench/revision_63f6b052ff83/pdf/arxiv/corpus/2401.01872v2.json` | 442888 | `a23629190b70ac30db7e84aff92f22ec6b1c9178409c05625c606b1a865aca7a` | downloaded_verified |
| vectara_open_ragbench | `data/raw/vectara_open_ragbench/revision_63f6b052ff83/pdf/arxiv/corpus/2405.19225v4.json` | 282859 | `12603e7c37af366ef87a3b10cf396bce4da8b3ac8644d8dc5975582cc8c91d1c` | downloaded_verified |
| vectara_open_ragbench | `data/raw/vectara_open_ragbench/revision_63f6b052ff83/pdf/arxiv/corpus/2412.12199v1.json` | 123763 | `31b0896a92dae68e58754d6faace17ff13b00961e56cfec50ca74bde57e035e8` | downloaded_verified |
| vectara_open_ragbench | `data/raw/vectara_open_ragbench/revision_63f6b052ff83/pdf/arxiv/corpus/2410.08709v3.json` | 1407907 | `8c6dd4d0f9632f540ad5e72ae902130a1445e7e7098f24c693037ba289c14a9a` | downloaded_verified |
| vectara_open_ragbench | `data/raw/vectara_open_ragbench/revision_63f6b052ff83/pdf/arxiv/corpus/2411.03915v2.json` | 247057 | `d65d2cac3149cd186ea387ff44e1c2067ae673bdd99dee93f7e5fe844b755995` | downloaded_verified |
| vectara_open_ragbench | `data/raw/vectara_open_ragbench/revision_63f6b052ff83/README.md` | 9387 | `7ca1c3ac21d3c52271e1e1e4fa7a2cedb6b94fcc498d30a4c58b8d350a61b679` | reused_verified |
| vectara_open_ragbench | `data/raw/vectara_open_ragbench/revision_63f6b052ff83/pdf/arxiv/answers.json` | 653040 | `2ab51b9e773ed10259043ad869789aa1621af601591da73d34db3551a2d662bd` | reused_verified |
| vectara_open_ragbench | `data/raw/vectara_open_ragbench/revision_63f6b052ff83/pdf/arxiv/pdf_urls.json` | 54002 | `e67b8246918ef1e92250b9c0b58cd830a58d68f9bc288dda01db53cdbc8d4298` | reused_verified |
| vectara_open_ragbench | `data/raw/vectara_open_ragbench/revision_63f6b052ff83/pdf/arxiv/qrels.json` | 302689 | `c2ad02c5461402e643cb363e7ae562b7bba4a3f5a4e7a5149707365c82848580` | reused_verified |
| vectara_open_ragbench | `data/raw/vectara_open_ragbench/revision_63f6b052ff83/pdf/arxiv/queries.json` | 602835 | `13822fc7efd6889eaf20a6809adfff1cf040699ec2254131a897850b922cac6f` | reused_verified |
| vectara_open_ragbench | `data/raw/vectara_open_ragbench/revision_63f6b052ff83/pdfs/2401.02564v2.pdf` | 37962962 | `c132e87f122e42391193e66d6633fddf83d1afc260043a04cb7dc61f9c74b171` | downloaded_verified |
| vectara_open_ragbench | `data/raw/vectara_open_ragbench/revision_63f6b052ff83/pdfs/2401.03305v2.pdf` | 1350224 | `5d55d6865aae3c83f5dbd904f3b9a62f15b37891f1f103f7e7e960f37f29742e` | downloaded_verified |
| vectara_open_ragbench | `data/raw/vectara_open_ragbench/revision_63f6b052ff83/pdfs/2401.06959v2.pdf` | 10390059 | `efa53974da43a1df4fa3bb87dcd0642fa7980d6b6f2f325d247a53230d7a29f7` | downloaded_verified |
| vectara_open_ragbench | `data/raw/vectara_open_ragbench/revision_63f6b052ff83/pdfs/2401.07294v4.pdf` | 486205 | `b94c25e68265ef160003671f0d98d49ef9362fcdfbdac1f03474b3439c656175` | downloaded_verified |
| vectara_open_ragbench | `data/raw/vectara_open_ragbench/revision_63f6b052ff83/pdfs/2401.14085v2.pdf` | 1712036 | `a110e28231ed5c7d47d6009967fb2b7cd07127dbb5c614264cac13d550c6d0c3` | downloaded_verified |
| vectara_open_ragbench | `data/raw/vectara_open_ragbench/revision_63f6b052ff83/pdfs/2401.17469v2.pdf` | 1032125 | `047409a027eac5f240576fc45d5f9341174c0f7d4b5c6e871c07fbce683a7bf2` | downloaded_verified |
| vectara_open_ragbench | `data/raw/vectara_open_ragbench/revision_63f6b052ff83/pdfs/2403.05373v2.pdf` | 593364 | `f8e245757f31d4e4259a70772c4f0b8d09b9a251ac18b24d113df010924b6f0b` | downloaded_verified |
| vectara_open_ragbench | `data/raw/vectara_open_ragbench/revision_63f6b052ff83/pdfs/2403.05412v2.pdf` | 170015 | `5f4db227e337abdd06ca81b93a0db897fc9215adb611202a18d695f19ea83af9` | downloaded_verified |
| vectara_open_ragbench | `data/raw/vectara_open_ragbench/revision_63f6b052ff83/pdfs/2403.06613v3.pdf` | 358846 | `c8637b38f22b5b0c2973a5121fea0e630d3bca42717d04579bc04f00b83e0155` | downloaded_verified |
| vectara_open_ragbench | `data/raw/vectara_open_ragbench/revision_63f6b052ff83/pdfs/2403.11010v3.pdf` | 1220308 | `220233127b2608fbdcfa3ba221d51965576e3b2db0f306444a12ea0e9ea05cd7` | downloaded_verified |
| vectara_open_ragbench | `data/raw/vectara_open_ragbench/revision_63f6b052ff83/pdfs/2403.11030v3.pdf` | 376204 | `6b4b23f5969fa6148bb7b65aaf7689d1e5fbd4c484ba4c1b30a2ccc4b327dc6c` | downloaded_verified |
| vectara_open_ragbench | `data/raw/vectara_open_ragbench/revision_63f6b052ff83/pdfs/2403.13015v2.pdf` | 6912605 | `863246a921a15bc1f7ac625202801571b93cd948f32c86c1767730667066de0a` | downloaded_verified |
| vectara_open_ragbench | `data/raw/vectara_open_ragbench/revision_63f6b052ff83/pdfs/2403.20331v2.pdf` | 5543453 | `a73d6c1ed70926ab7e18ec974bc9ae2be6bee2778f205ae81dc1451c8d0e55b8` | downloaded_verified |
| vectara_open_ragbench | `data/raw/vectara_open_ragbench/revision_63f6b052ff83/pdfs/2404.00822v2.pdf` | 663552 | `dd35d8eeb6b0ba66963f966d31ee6d7f11cd30966c90516d728d127e334384fb` | downloaded_verified |
| vectara_open_ragbench | `data/raw/vectara_open_ragbench/revision_63f6b052ff83/pdfs/2404.09796v2.pdf` | 290171 | `e227ed935d47b17a1bc64a374d862e1cc8c44955a11c315f9de96f263dd045bf` | downloaded_verified |
| vectara_open_ragbench | `data/raw/vectara_open_ragbench/revision_63f6b052ff83/pdfs/2404.14603v2.pdf` | 1166522 | `f21e5a13acf684a21e0ef06a5c177b71e6bdbdbd2cba2e0f9ea96b05086b458c` | downloaded_verified |
| vectara_open_ragbench | `data/raw/vectara_open_ragbench/revision_63f6b052ff83/pdfs/2404.18137v2.pdf` | 244284 | `8d8df18ca888886dd88e9329b0e3684ded5cf4cf30ecdfb4f2fb1695d285e9a5` | downloaded_verified |
| vectara_open_ragbench | `data/raw/vectara_open_ragbench/revision_63f6b052ff83/pdfs/2404.19707v4.pdf` | 1596055 | `683da08b9b6a9220998fabb93736a72a2a4a7fb69722461e3553e463654592ea` | downloaded_verified |
| vectara_open_ragbench | `data/raw/vectara_open_ragbench/revision_63f6b052ff83/pdfs/2405.07102v4.pdf` | 8695421 | `d795db59a7b031462b8e4b12cbca357f509dce09f94561ccfdd0fb7ef57c13ae` | downloaded_verified |
| vectara_open_ragbench | `data/raw/vectara_open_ragbench/revision_63f6b052ff83/pdfs/2405.12292v3.pdf` | 2085084 | `59b27a627a8d42ad6f761b1205275db81901ebf6690a8e38cf369606c070e3af` | downloaded_verified |
| vectara_open_ragbench | `data/raw/vectara_open_ragbench/revision_63f6b052ff83/pdfs/2405.18521v2.pdf` | 539072 | `6a8f10f3fe868bc1eee7e61a8273cd0d5d74f75e10715f1eba72d59e2d2915ba` | downloaded_verified |
| vectara_open_ragbench | `data/raw/vectara_open_ragbench/revision_63f6b052ff83/pdfs/2405.20415v3.pdf` | 1665126 | `d4f0714269957245a9671f25461341f4ed49bcb3930cabc3fb22929384ed1003` | downloaded_verified |
| vectara_open_ragbench | `data/raw/vectara_open_ragbench/revision_63f6b052ff83/pdfs/2405.20936v5.pdf` | 3218196 | `b0a7f6f570d5af4b39aa06a4a23d291117a6d71e2060b9cfd1f39582831bf035` | downloaded_verified |
| vectara_open_ragbench | `data/raw/vectara_open_ragbench/revision_63f6b052ff83/pdfs/2406.04928v3.pdf` | 7035555 | `374f7bd6ea0652d4ae2b22afe88ad2ec09a50869bdef297360e695a4b36825c2` | downloaded_verified |
| vectara_open_ragbench | `data/raw/vectara_open_ragbench/revision_63f6b052ff83/pdfs/2406.07726v3.pdf` | 254320 | `c4bc7a90dd549b4811864b17b27617aec45a3ee16557a732270368f790422220` | downloaded_verified |
| vectara_open_ragbench | `data/raw/vectara_open_ragbench/revision_63f6b052ff83/pdfs/2406.09983v2.pdf` | 3028145 | `91eaffadfd2a89bb85e970b5f9809fc2933cd009d51e30c34bb88b2e1c93c8bb` | downloaded_verified |
| vectara_open_ragbench | `data/raw/vectara_open_ragbench/revision_63f6b052ff83/pdfs/2406.10343v4.pdf` | 834652 | `f78e8d2946608ced9a173f7105cc2b7516b4868c4128537bf9b9d79e914cedf1` | downloaded_verified |
| vectara_open_ragbench | `data/raw/vectara_open_ragbench/revision_63f6b052ff83/pdfs/2406.11917v2.pdf` | 15745182 | `73a4a01e393c1b585b149f9f88dd9b7f056bf246de3b03de3b84646a5cf2af70` | downloaded_verified |
| vectara_open_ragbench | `data/raw/vectara_open_ragbench/revision_63f6b052ff83/pdfs/2406.13337v3.pdf` | 612615 | `2ddfe83cdbc70e9d690b3a6cf3c88f6d62a92d3e6c3dbc78a1e7a56a9cc5bbfc` | downloaded_verified |
| vectara_open_ragbench | `data/raw/vectara_open_ragbench/revision_63f6b052ff83/pdfs/2406.13839v2.pdf` | 11238990 | `af949e74f975cab1c9c048a70cdeeba21197c15df8b61276ad744a14a96b7cdf` | downloaded_verified |
| vectara_open_ragbench | `data/raw/vectara_open_ragbench/revision_63f6b052ff83/pdfs/2406.15341v3.pdf` | 1364730 | `a736e1f4af1ac40df8d1727de6722e005292ffdc20ea002a847ac5114d2ce790` | downloaded_verified |
| vectara_open_ragbench | `data/raw/vectara_open_ragbench/revision_63f6b052ff83/pdfs/2407.09711v4.pdf` | 647723 | `e765d6e857912adf4b0174a995a25df1a6434630eeec27219abc781038fddcac` | downloaded_verified |
| vectara_open_ragbench | `data/raw/vectara_open_ragbench/revision_63f6b052ff83/pdfs/2407.13314v3.pdf` | 1565411 | `09113b0fec3b89df516fbd7158c0738b28ec433d5d445cb055c85814c7848e07` | downloaded_verified |
| vectara_open_ragbench | `data/raw/vectara_open_ragbench/revision_63f6b052ff83/pdfs/2407.14986v2.pdf` | 2696067 | `cb0b3fff61500a0a39ecd001a8053b4cbe7e22bc7dc0a739f123016bf2b6dee4` | downloaded_verified |
| vectara_open_ragbench | `data/raw/vectara_open_ragbench/revision_63f6b052ff83/pdfs/2407.16566v5.pdf` | 1548509 | `ca7248e286fc8ef552b668ec0c4635e0e88161087faddab346c99e065665007d` | downloaded_verified |
| vectara_open_ragbench | `data/raw/vectara_open_ragbench/revision_63f6b052ff83/pdfs/2407.17401v3.pdf` | 1011197 | `1d98f00396789bd883a5c7d970fcad041842cf0a7a4a994b6dead1f013cc444f` | downloaded_verified |
| vectara_open_ragbench | `data/raw/vectara_open_ragbench/revision_63f6b052ff83/pdfs/2408.01242v3.pdf` | 5153823 | `b1032d4b08e47c0a6d61f74cb42251de5521a5262c3615e861c77209a6ee356b` | downloaded_verified |
| vectara_open_ragbench | `data/raw/vectara_open_ragbench/revision_63f6b052ff83/pdfs/2408.03820v2.pdf` | 2682492 | `8c4e3661bc6bf01b71df6d66de83d23b35d5ea9a50ec1755d6feb84cc1542b08` | downloaded_verified |
| vectara_open_ragbench | `data/raw/vectara_open_ragbench/revision_63f6b052ff83/pdfs/2408.05109v4.pdf` | 7881008 | `57cfe1e19a4e0435e83cad95df9a922a5786930f1435ee84b522bc2018fa7560` | downloaded_verified |
| vectara_open_ragbench | `data/raw/vectara_open_ragbench/revision_63f6b052ff83/pdfs/2408.07618v3.pdf` | 11532543 | `ca6417b47e85e7ee32b337c804bc5956215024411db7bf39e73c78e8adb0992f` | downloaded_verified |
| vectara_open_ragbench | `data/raw/vectara_open_ragbench/revision_63f6b052ff83/pdfs/2408.11915v2.pdf` | 3281046 | `1b512917011cd9e65d87c91cec8088750a0669c64dcfe796963d944e88ed0e30` | downloaded_verified |
| vectara_open_ragbench | `data/raw/vectara_open_ragbench/revision_63f6b052ff83/pdfs/2408.13230v2.pdf` | 10710808 | `2ada7865a7c64e0ae6dbd360ad23054b3151f1cd839bbed62c10183a3c1ea294` | downloaded_verified |
| vectara_open_ragbench | `data/raw/vectara_open_ragbench/revision_63f6b052ff83/pdfs/2408.14335v2.pdf` | 511515 | `9376948c21cdc95e6d7e645d28bd75516d21dec034aa9373cd8130c477c60c0d` | downloaded_verified |
| vectara_open_ragbench | `data/raw/vectara_open_ragbench/revision_63f6b052ff83/pdfs/2408.14507v2.pdf` | 643271 | `70fcfa0a6d6827030bea31dfc8aab8f1e7a91d2664de233ab97cf4a20a055e76` | downloaded_verified |
| vectara_open_ragbench | `data/raw/vectara_open_ragbench/revision_63f6b052ff83/pdfs/2408.17188v2.pdf` | 768050 | `0fe53173eb9f3deb927f497aea0c504930f753e8c3a25545e589772eb49d9906` | downloaded_verified |
| vectara_open_ragbench | `data/raw/vectara_open_ragbench/revision_63f6b052ff83/pdfs/2409.02275v2.pdf` | 8740175 | `7b6435e49e3c8ef0f93d9accaf8269d486fbd8655e4c04e6e09f0a3851acdf97` | downloaded_verified |
| vectara_open_ragbench | `data/raw/vectara_open_ragbench/revision_63f6b052ff83/pdfs/2409.02293v3.pdf` | 12342337 | `ea422053f3fd1f9f497ce871d61d7c2d474e94c6b36de5dec7660b1473155b4a` | downloaded_verified |
| vectara_open_ragbench | `data/raw/vectara_open_ragbench/revision_63f6b052ff83/pdfs/2409.02772v2.pdf` | 1601820 | `4a02f1b9d73d963c78be9db25f27cd1279a908c83becaaa543495ab3391382d4` | downloaded_verified |
| vectara_open_ragbench | `data/raw/vectara_open_ragbench/revision_63f6b052ff83/pdfs/2409.07413v5.pdf` | 7741913 | `3bd67d327f6d32d6fbe9b6b1fa3bd21f66060b4238586ab268f61f5c8f2a45cf` | downloaded_verified |
| vectara_open_ragbench | `data/raw/vectara_open_ragbench/revision_63f6b052ff83/pdfs/2409.07486v2.pdf` | 1701525 | `0c99e230be680ed5c59aeb075e4e5032142f046d6d2350376071cc13ce43494d` | downloaded_verified |
| vectara_open_ragbench | `data/raw/vectara_open_ragbench/revision_63f6b052ff83/pdfs/2409.08951v2.pdf` | 609671 | `07fea1ca6432151017dc0c79d8c46458ace9bd164f678ba4cabc3070415c9fcd` | downloaded_verified |
| vectara_open_ragbench | `data/raw/vectara_open_ragbench/revision_63f6b052ff83/pdfs/2409.11339v2.pdf` | 570365 | `ef723b387a46d7680a36bdcb7ac9ba511b9bf4701c6de62381c6f2dd7736b31b` | downloaded_verified |
| vectara_open_ragbench | `data/raw/vectara_open_ragbench/revision_63f6b052ff83/pdfs/2409.12237v2.pdf` | 2339020 | `5df30dfd853a3763c757de6fb1c04f916a18ce749a92bd9bc4c03315cdd0cd62` | downloaded_verified |
| vectara_open_ragbench | `data/raw/vectara_open_ragbench/revision_63f6b052ff83/pdfs/2409.15621v2.pdf` | 15966918 | `a1087f676a19f310aad45648d98c212b3dfb8089c737d514d2d6c310f450643e` | downloaded_verified |
| vectara_open_ragbench | `data/raw/vectara_open_ragbench/revision_63f6b052ff83/pdfs/2410.00908v2.pdf` | 2343246 | `167df3428b95418ed27e64f16260acff2d33ea5d3e38eeac0e199aebbe0d8d96` | downloaded_verified |
| vectara_open_ragbench | `data/raw/vectara_open_ragbench/revision_63f6b052ff83/pdfs/2410.01862v2.pdf` | 1013170 | `f36833938f1ed04d7b6decb4214ea8a3dafe5f2a317f598b8d9eb7e2ac5fe2bc` | downloaded_verified |
| vectara_open_ragbench | `data/raw/vectara_open_ragbench/revision_63f6b052ff83/pdfs/2410.01890v2.pdf` | 467135 | `6d7918baf8c143b6940bcb6da147d5599d365b3a2b067b5be2add9f1cdc0f616` | downloaded_verified |
| vectara_open_ragbench | `data/raw/vectara_open_ragbench/revision_63f6b052ff83/pdfs/2410.05454v2.pdf` | 9852627 | `1b7d15ad1c57ca307531f9c68315092a9d014978a534089979716f8fa6faf29e` | downloaded_verified |
| vectara_open_ragbench | `data/raw/vectara_open_ragbench/revision_63f6b052ff83/pdfs/2410.05459v2.pdf` | 1879781 | `700719b9544e9f7ad44a2dd250c11b12b3585e3335dadc86d9ebe9d47cf32e0f` | downloaded_verified |
| vectara_open_ragbench | `data/raw/vectara_open_ragbench/revision_63f6b052ff83/pdfs/2410.08143v2.pdf` | 899414 | `6277c6bfb2b651bda581a76b5a56e16ac425cad111e29ded5d07597acc464a41` | downloaded_verified |
| vectara_open_ragbench | `data/raw/vectara_open_ragbench/revision_63f6b052ff83/pdfs/2410.08147v8.pdf` | 748389 | `b810f6e8b41ef65932c5f59cc852942ba9558f2e7bd045831fac77cfb0073bb0` | downloaded_verified |
| vectara_open_ragbench | `data/raw/vectara_open_ragbench/revision_63f6b052ff83/pdfs/2410.11034v2.pdf` | 13713964 | `9467dab10eca930ab171d76a6f349cd1885cd4ab4ed2062bc0ad35ff9ddf0b66` | downloaded_verified |
| vectara_open_ragbench | `data/raw/vectara_open_ragbench/revision_63f6b052ff83/pdfs/2410.11399v2.pdf` | 602496 | `81e2776f95a0306f29052149a650f0a614ebbb6fef16774d4513080476ac216e` | downloaded_verified |
| vectara_open_ragbench | `data/raw/vectara_open_ragbench/revision_63f6b052ff83/pdfs/2410.11712v2.pdf` | 32890916 | `da0d1f53d3f8f923a02384e248f344d91015e0b7dee0365f6d554f36c33918a6` | downloaded_verified |
| vectara_open_ragbench | `data/raw/vectara_open_ragbench/revision_63f6b052ff83/pdfs/2410.12036v2.pdf` | 11765492 | `8435cb510f533f87b9c0e808f113e04571b6cd4543a08a3765b8dd5933594ba4` | downloaded_verified |
| vectara_open_ragbench | `data/raw/vectara_open_ragbench/revision_63f6b052ff83/pdfs/2410.14317v2.pdf` | 353651 | `ea5602a47840d9de7860819be50491e39fdb38eb69b83c512b9dc041201ac9ab` | downloaded_verified |
| vectara_open_ragbench | `data/raw/vectara_open_ragbench/revision_63f6b052ff83/pdfs/2410.17420v2.pdf` | 1807664 | `af9777ad37f062f3eb0e636462a6b4921954c8008e5176582931648ce8dec1d4` | downloaded_verified |
| vectara_open_ragbench | `data/raw/vectara_open_ragbench/revision_63f6b052ff83/pdfs/2410.20267v2.pdf` | 3928158 | `82a8af161bbf91df970ed1e28e9094227dfbd9ff011af78ac97aa99936d3ce29` | downloaded_verified |
| vectara_open_ragbench | `data/raw/vectara_open_ragbench/revision_63f6b052ff83/pdfs/2410.20982v2.pdf` | 690671 | `f00837e4acc3cf30653b8e399d663600a53b3f87c4eac4a1d5c697c0f32d3962` | downloaded_verified |
| vectara_open_ragbench | `data/raw/vectara_open_ragbench/revision_63f6b052ff83/pdfs/2411.00296v4.pdf` | 523787 | `19faca11919dab6f8b97589ef5a027fdb836ee7c262e284c683b71489ffe9c2e` | downloaded_verified |
| vectara_open_ragbench | `data/raw/vectara_open_ragbench/revision_63f6b052ff83/pdfs/2411.03309v2.pdf` | 439814 | `d9c17b9558aa1f57b1ff980a7525a0bf1c04454ba86e74836b8f1f00ef33e04d` | downloaded_verified |
| vectara_open_ragbench | `data/raw/vectara_open_ragbench/revision_63f6b052ff83/pdfs/2411.05391v4.pdf` | 113348 | `6311cc09387431a34e3c7baa10ac1c878f333423269979ae0d01ab09dfb6938f` | downloaded_verified |
| vectara_open_ragbench | `data/raw/vectara_open_ragbench/revision_63f6b052ff83/pdfs/2411.05803v4.pdf` | 3051187 | `47ab9697181977124d64495a381ee7df1a93afe4e451e75635b9355f84239c48` | downloaded_verified |
| vectara_open_ragbench | `data/raw/vectara_open_ragbench/revision_63f6b052ff83/pdfs/2411.06875v3.pdf` | 714025 | `e98feb74e86f849bfcd1cf8508c3212d4c0ab39264e12613440f2b68e8e9ba2d` | downloaded_verified |
| vectara_open_ragbench | `data/raw/vectara_open_ragbench/revision_63f6b052ff83/pdfs/2411.07216v2.pdf` | 36005882 | `30b54dee3ef1dd0caa32903c34e31f74b56460d7b6823a59b5cc79b6988f4774` | downloaded_verified |
| vectara_open_ragbench | `data/raw/vectara_open_ragbench/revision_63f6b052ff83/pdfs/2411.09808v3.pdf` | 505032 | `36d7f03b75b53ac9ba9a2f26ce27822a514e1af3cbd7af04948ff554ed57c665` | downloaded_verified |
| vectara_open_ragbench | `data/raw/vectara_open_ragbench/revision_63f6b052ff83/pdfs/2411.11402v4.pdf` | 495857 | `a209a21dbd3fcb1243c0df1897f8e8303d2257dcaa3a56f20a31d7a9282382f5` | downloaded_verified |
| vectara_open_ragbench | `data/raw/vectara_open_ragbench/revision_63f6b052ff83/pdfs/2411.11853v3.pdf` | 4303817 | `556bd2644311758daff83644589be164bcfd59df49fb15e054a1afa7719d1497` | downloaded_verified |
| vectara_open_ragbench | `data/raw/vectara_open_ragbench/revision_63f6b052ff83/pdfs/2411.12375v3.pdf` | 757160 | `58d4368f4c72583d3d56feda01390622d117d526b4b72ce7a89f27b17e392010` | downloaded_verified |
| vectara_open_ragbench | `data/raw/vectara_open_ragbench/revision_63f6b052ff83/pdfs/2411.12860v4.pdf` | 392688 | `e19e7afb3ccac0439cdbaa5b7f557a1ab8068e44b0dc104659f20bfa82f08733` | downloaded_verified |
| vectara_open_ragbench | `data/raw/vectara_open_ragbench/revision_63f6b052ff83/pdfs/2411.16245v2.pdf` | 1056268 | `22a8a3444f6a1967b72b0e1b96121b18a7e49866b718dd1eed43c2f4b9698a90` | downloaded_verified |
| vectara_open_ragbench | `data/raw/vectara_open_ragbench/revision_63f6b052ff83/pdfs/2411.17165v2.pdf` | 476047 | `3d47d332edec7bfdc1bb37525ddd764cf77ae3d7d45fb71bc482110f9698d7d1` | downloaded_verified |
| vectara_open_ragbench | `data/raw/vectara_open_ragbench/revision_63f6b052ff83/pdfs/2411.17395v2.pdf` | 824459 | `bba0939dc7bacbf19c8e6c7e2db9da6e160afc5eb55c4bd53e5ec53d2118abac` | downloaded_verified |
| vectara_open_ragbench | `data/raw/vectara_open_ragbench/revision_63f6b052ff83/pdfs/2411.18086v2.pdf` | 1633934 | `f3b2e818fd7e13a9c1a34b9813bf6b63e8ae2631c1b04b5299e22a33806cf1a4` | downloaded_verified |
| vectara_open_ragbench | `data/raw/vectara_open_ragbench/revision_63f6b052ff83/pdfs/2411.18481v2.pdf` | 1982681 | `35d4ac23c867d02d38541f5051cdba48487c3e7eb428ec615d0351f34d7f5acc` | downloaded_verified |
| vectara_open_ragbench | `data/raw/vectara_open_ragbench/revision_63f6b052ff83/pdfs/2411.18627v2.pdf` | 10108429 | `fdefb9d12b24e2b59980043baefef8d2452ab929f1d6c416f24dc82bb526c57e` | downloaded_verified |
| vectara_open_ragbench | `data/raw/vectara_open_ragbench/revision_63f6b052ff83/pdfs/2411.19887v2.pdf` | 451050 | `f825e1be4a3e4fe802d134a9e946c757ba664e2bc7c93fe8ebfd9022e169e14a` | downloaded_verified |
| vectara_open_ragbench | `data/raw/vectara_open_ragbench/revision_63f6b052ff83/pdfs/2412.00710v2.pdf` | 262659 | `de8473797eb159ea7fcbfe8b1bcc83cd255c3f22c127c15bc3d4a547eef1352a` | downloaded_verified |
| vectara_open_ragbench | `data/raw/vectara_open_ragbench/revision_63f6b052ff83/pdfs/2412.04468v2.pdf` | 12472950 | `5fff8ff2ee969b8da38efec27d40a68c9751204b91aeb622c3e503beb333cdc5` | downloaded_verified |
| vectara_open_ragbench | `data/raw/vectara_open_ragbench/revision_63f6b052ff83/pdfs/2412.05495v6.pdf` | 336060 | `619d6fcc16da06b23ec7b50bd151579e1343b7f4c552181f58c53ad13bee7eec` | downloaded_verified |
| vectara_open_ragbench | `data/raw/vectara_open_ragbench/revision_63f6b052ff83/pdfs/2412.06343v3.pdf` | 858050 | `4b5ba9fbff48c35e708b5b2a95c9b7ec0340e9bba6e36f6308b9cd89f80dcd5f` | downloaded_verified |
| vectara_open_ragbench | `data/raw/vectara_open_ragbench/revision_63f6b052ff83/pdfs/2412.06611v2.pdf` | 379278 | `a85f8cce73a9f45d86b5e559edc4e53e74c561f72677f8df402a6884d471db5b` | downloaded_verified |
| vectara_open_ragbench | `data/raw/vectara_open_ragbench/revision_63f6b052ff83/pdfs/2412.08070v2.pdf` | 2155938 | `fea640372b4c087450764c880a3077093dd1e191d35afcf3ade40249307780c0` | downloaded_verified |
| vectara_open_ragbench | `data/raw/vectara_open_ragbench/revision_63f6b052ff83/pdfs/2412.10128v2.pdf` | 568951 | `bd396c550154b7dd6851623163892afc213dfa01c2aea91bbf4ee3d78024a023` | downloaded_verified |
| vectara_open_ragbench | `data/raw/vectara_open_ragbench/revision_63f6b052ff83/pdfs/2412.11130v5.pdf` | 811570 | `36edf4eaba8f91e341441d91af65c5180ae086847d6fd96da2a04c9c3fa320ac` | downloaded_verified |
| vectara_open_ragbench | `data/raw/vectara_open_ragbench/revision_63f6b052ff83/pdfs/2412.11336v3.pdf` | 6313255 | `4b7bdd3418fc45ec6218e33c3d3860aa06ea8a074c6b4ddb03ba21adb28609f7` | downloaded_verified |
| vectara_open_ragbench | `data/raw/vectara_open_ragbench/revision_63f6b052ff83/pdfs/2412.11338v2.pdf` | 1942643 | `6dd064a23161ab7826cf07b20129bf4821a42d622f64ee98fc28778bfd2b5638` | downloaded_verified |
| vectara_open_ragbench | `data/raw/vectara_open_ragbench/revision_63f6b052ff83/pdfs/2412.14918v3.pdf` | 6034703 | `784b2eb32bd16e42c7932e2412a6e8c21fa202cdbd0969584d756ae43706a34a` | downloaded_verified |
| vectara_open_ragbench | `data/raw/vectara_open_ragbench/revision_63f6b052ff83/pdfs/2412.17119v3.pdf` | 501299 | `8b61b43a36a399b74190a621380035577caa599ec4d6d6ce3853ea949750658e` | downloaded_verified |
| vectara_open_ragbench | `data/raw/vectara_open_ragbench/revision_63f6b052ff83/pdfs/2412.19754v3.pdf` | 3777937 | `1cf79f0d2d6acb211374dd8a4b6db99566dfa381ce1f80340c7d3ff27462a2fc` | downloaded_verified |
| vectara_open_ragbench | `data/raw/vectara_open_ragbench/revision_63f6b052ff83/pdfs/2412.14836v3.pdf` | 538522 | `39fea8109a7bc449da9fd76e7e5f136682953bdb2f1792fe2bc7b894545adc3c` | downloaded_verified |
| vectara_open_ragbench | `data/raw/vectara_open_ragbench/revision_63f6b052ff83/pdfs/2411.05601v2.pdf` | 654332 | `0b2d18b16d9a08f545614f5cf4f4834b3f03037865331233ec2d04416c78cb42` | downloaded_verified |
| vectara_open_ragbench | `data/raw/vectara_open_ragbench/revision_63f6b052ff83/pdfs/2411.13579v1.pdf` | 408552 | `ea4034d2337156ca963dae169ca00fe7c6ef28ef999a81d04347b3369d9695eb` | downloaded_verified |
| vectara_open_ragbench | `data/raw/vectara_open_ragbench/revision_63f6b052ff83/pdfs/2412.07042v1.pdf` | 1474440 | `fe9169f28801f6616bc4c366a31eaacdbefec4bc1e9072b831373b42e6e5ab43` | downloaded_verified |
| vectara_open_ragbench | `data/raw/vectara_open_ragbench/revision_63f6b052ff83/pdfs/2409.20319v2.pdf` | 1969034 | `cdc50d095a589fa842e14ee3a3b44877d82007b2b78d0a3a5ab577a31bad980f` | downloaded_verified |
| vectara_open_ragbench | `data/raw/vectara_open_ragbench/revision_63f6b052ff83/pdfs/2401.01872v2.pdf` | 895660 | `30bbe45bf6d852c1ee9801b9367ff84bedd8c93a0ff6af424202a58315648e1b` | downloaded_verified |
| vectara_open_ragbench | `data/raw/vectara_open_ragbench/revision_63f6b052ff83/pdfs/2405.19225v4.pdf` | 856485 | `e4f513a54fedb737717cb09970d7c8a98186ec5093992e7cc06dbc6096a27cd0` | downloaded_verified |
| vectara_open_ragbench | `data/raw/vectara_open_ragbench/revision_63f6b052ff83/pdfs/2412.12199v1.pdf` | 640319 | `22708de6b4994926c88cf1c72c8c168aebfb1b3ae388118b1f1097dcaeab4211` | downloaded_verified |
| vectara_open_ragbench | `data/raw/vectara_open_ragbench/revision_63f6b052ff83/pdfs/2410.08709v3.pdf` | 3305254 | `0e88421a99d5e2a0bbe1ce303c54ce1ccf11b66a117250861af9990b3d7b389c` | downloaded_verified |
| vectara_open_ragbench | `data/raw/vectara_open_ragbench/revision_63f6b052ff83/pdfs/2411.03915v2.pdf` | 6008281 | `dd043d331bd7f053a2c411b20f032117e1d93181fa8b10f6d7cd99bc9c544fb3` | downloaded_verified |

## 5. Vectara subset

- Selected positive/source papers: 100
- Selected questions: 875
- Dev documents: 80
- Test documents: 20
- Dev questions: 702
- Test questions: 173
- Global distractors: 10
- PDFs available locally: 110
- Seed: 20261221
- Algorithm: positive-qrel coverage greedy selection; query-document connected-component split
- PDF downloads enabled: True
- Unresolved mappings/downloads: 0

### OmniDocBench page sample

- Counts: {"pages": 30, "dev": 15, "test": 15, "document_types": 10}

## 6. Memory datasets

### memoryagentbench
- Accurate_Retrieval: rows=22, dev=14, test=8, agent-input rows=22
- Conflict_Resolution: rows=8, dev=6, test=2, agent-input rows=8
- Long_Range_Understanding: rows=110, dev=87, test=23, agent-input rows=110
- Test_Time_Learning: rows=6, dev=5, test=1, agent-input rows=6
- Agent-input artifacts present: 8
  - `data/selected/memory_subsets/memoryagentbench/Accurate_Retrieval/agent_inputs/dev.jsonl`
  - `data/selected/memory_subsets/memoryagentbench/Accurate_Retrieval/agent_inputs/test.jsonl`
  - `data/selected/memory_subsets/memoryagentbench/Conflict_Resolution/agent_inputs/dev.jsonl`
  - `data/selected/memory_subsets/memoryagentbench/Conflict_Resolution/agent_inputs/test.jsonl`
  - `data/selected/memory_subsets/memoryagentbench/Long_Range_Understanding/agent_inputs/dev.jsonl`
  - `data/selected/memory_subsets/memoryagentbench/Long_Range_Understanding/agent_inputs/test.jsonl`
  - `data/selected/memory_subsets/memoryagentbench/Test_Time_Learning/agent_inputs/dev.jsonl`
  - `data/selected/memory_subsets/memoryagentbench/Test_Time_Learning/agent_inputs/test.jsonl`
- Evaluation-only artifacts present: 8
  - `data/evaluation_only/memory/memoryagentbench/Accurate_Retrieval/dev.jsonl`
  - `data/evaluation_only/memory/memoryagentbench/Accurate_Retrieval/test.jsonl`
  - `data/evaluation_only/memory/memoryagentbench/Conflict_Resolution/dev.jsonl`
  - `data/evaluation_only/memory/memoryagentbench/Conflict_Resolution/test.jsonl`
  - `data/evaluation_only/memory/memoryagentbench/Long_Range_Understanding/dev.jsonl`
  - `data/evaluation_only/memory/memoryagentbench/Long_Range_Understanding/test.jsonl`
  - `data/evaluation_only/memory/memoryagentbench/Test_Time_Learning/dev.jsonl`
  - `data/evaluation_only/memory/memoryagentbench/Test_Time_Learning/test.jsonl`

### longmemeval
- oracle counts: {"records": 500, "dev": 400, "test": 100, "abstention": 30}
- s counts: {"records": 500, "dev": 400, "test": 100, "abstention": 30}
- Agent-input artifacts present: 4
  - `data/selected/memory_subsets/longmemeval/oracle/agent_inputs/dev.jsonl`
  - `data/selected/memory_subsets/longmemeval/oracle/agent_inputs/test.jsonl`
  - `data/selected/memory_subsets/longmemeval/s/agent_inputs/dev.jsonl`
  - `data/selected/memory_subsets/longmemeval/s/agent_inputs/test.jsonl`
- Evaluation-only artifacts present: 4
  - `data/evaluation_only/memory/longmemeval/oracle/dev.jsonl`
  - `data/evaluation_only/memory/longmemeval/oracle/test.jsonl`
  - `data/evaluation_only/memory/longmemeval/s/dev.jsonl`
  - `data/evaluation_only/memory/longmemeval/s/test.jsonl`

### agent_memory_benchmark
- Counts: {"turns": 100, "question_records": 20}
- Agent-input artifacts present: 1
  - `data/selected/memory_subsets/agent_memory_benchmark/agent_inputs/conversation.json`
- Evaluation-only artifacts present: 2
  - `data/evaluation_only/memory/agent_memory_benchmark/conversation_labels.json`
  - `data/evaluation_only/memory/agent_memory_benchmark/questions.json`

### locomo
- Counts: {"conversations": 10, "dev": 8, "test": 2}
- Agent-input artifacts present: 2
  - `data/selected/memory_subsets/locomo/agent_inputs/dev.jsonl`
  - `data/selected/memory_subsets/locomo/agent_inputs/test.jsonl`
- Evaluation-only artifacts present: 2
  - `data/evaluation_only/memory/locomo/dev.jsonl`
  - `data/evaluation_only/memory/locomo/test.jsonl`
- Conversation counts: {"conversations": 10, "dev": 8, "test": 2}

## 7. Validation results

| Check | Result | Details |
|---|---|---|
| Download integrity and artifact parsing | PASS | 0 error(s) |
| Dev/test split checks | CHECKED | See validation details below |
| Git ignore | PASS | all generated-data directories are ignored |

## 8. Deferred datasets

Not downloaded: Galileo RAGBench, FRAMES, the Hugging Face documentation corpus and the LongMemEval M variant. OmniDocBench was deferred by the runbook; a small page sample is now included (docs/DECISIONS.md, row 10).

## 9. Known issues and limitations

- LoCoMo: ten conversations, so only two in test. Results cannot support strong claims.
- LongMemEval: 1369 filler sessions appear in both dev and test. Evidence sessions do not.
- MemoryAgentBench: fewer than 10 independent contexts, so diagnostic only: Accurate_Retrieval, Conflict_Resolution, Test_Time_Learning. Rows that reuse LongMemEval test questions are kept in test.
- Vectara: the test split has 20 papers. Withheld-source questions are not proven unanswerable.
- omnidocbench: No licence field. Card: research purposes only, not for commercial use; do not redistribute pages.
- vectara_open_ragbench: Benchmark licence does not grant rights to the underlying arXiv papers.

## 10. Reproduction commands

```powershell
uv run python scripts/acquire_datasets.py init
uv run python scripts/acquire_datasets.py inspect
uv run python scripts/acquire_datasets.py download
uv run python scripts/acquire_datasets.py subset
uv run python scripts/acquire_datasets.py validate
uv run python scripts/acquire_datasets.py report
uv run python scripts/acquire_datasets.py all --download-pdfs
uv run python scripts/acquire_datasets.py audit
```

## 11. Final acceptance decision

- **PASS WITH LIMITATIONS**
- A clean download-integrity check does not by itself prove parser readiness.
- Review licences, source revisions, split counts, and gold-data separation before closing Phase 0.
