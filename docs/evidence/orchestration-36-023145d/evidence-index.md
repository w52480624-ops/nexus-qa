# 36 场景原始证据索引（023145d）

- 生成时间：2026-12-25T05:54:24.032066+00:00
- 候选：023145d911ebaa2ea0795113a01b8d50d7a01a25 / build 073e4aa49b7e / assets/index-C8jcn_H6.js
- 真实 App：/Applications/NEXUS Agent QA.app（测试副本，浅紫背景 Dock 图标；源安装包 /Applications/NEXUS Agent.app，CFBundleVersion cc250fc，PID 76856）
- 生产：8736f0d docs(agents): 永久明确测试必须使用真实 Mac App，不得以网页替代 / build db3d75e0822f（未切换）
- 结构：每条记录含会话 ID、Turn/请求关联 ID、实际输入输出、Approval、Run/Plan/Dispatcher、截图；原始对话与 Run 详情按场景分目录保存。

| 场景#轮次 | 判定 | Conversation ID | 记录文件 | 截图 | 会话快照 |
|---|---|---|---|---|---|
| CO-AGENT-01#r1 | FAIL | fdc72c33-54f5-46e6-9f6b-49536f6c1936 | raw/CO-AGENT-01/round1.json | 事后复核: shots/CO-AGENT-01-r1-postrun.png | raw/CO-AGENT-01/round1-conversation.json |
| CO-AGENT-01#r2 | FAIL | cc6f32f0-b842-4f1c-9b5c-082389d02bd5 | raw/CO-AGENT-01/round2.json | 事后复核: shots/CO-AGENT-01-r2-postrun.png | raw/CO-AGENT-01/round2-conversation.json |
| CO-AGENT-02#r1 | BLOCKED | 221eea7b-dd6c-4b70-b0ba-99f7ff64bb5d | raw/CO-AGENT-02/round1.json | 事后复核: shots/CO-AGENT-02-r1-postrun.png | raw/CO-AGENT-02/round1-conversation.json |
| CO-AGENT-02#r2 | BLOCKED | 8dae901e-b4b7-4288-aa22-5dd7c45883cb | raw/CO-AGENT-02/round2.json | 事后复核: shots/CO-AGENT-02-r2-postrun.png | raw/CO-AGENT-02/round2-conversation.json |
| CO-AGENT-03#r1 | BLOCKED | 14c9335e-45da-47c0-b81d-25c67ffffc85 | raw/CO-AGENT-03/round1.json | 事后复核: shots/CO-AGENT-03-r1-postrun.png | raw/CO-AGENT-03/round1-conversation.json |
| CO-AGENT-03#r2 | BLOCKED | a7de5528-062a-460b-a395-17c4de03832e | raw/CO-AGENT-03/round2.json | 事后复核: shots/CO-AGENT-03-r2-postrun.png | raw/CO-AGENT-03/round2-conversation.json |
| CO-CHAIN-01#r1 | FAIL | 7276125c-c136-4d89-86d4-d9939adfdab0 | raw/CO-CHAIN-01/round1.json | 事后复核: shots/CO-CHAIN-01-r1-postrun.png | raw/CO-CHAIN-01/round1-conversation.json |
| CO-CHAIN-01#r2 | FAIL | 0fb05ebf-5434-4904-9dea-09d8332d463c | raw/CO-CHAIN-01/round2.json | 事后复核: shots/CO-CHAIN-01-r2-postrun.png | raw/CO-CHAIN-01/round2-conversation.json |
| CO-CHAIN-02#r1 | FAIL | 36001914-d863-4fe9-bfff-40454fef2259 | raw/CO-CHAIN-02/round1.json | 事后复核: shots/CO-CHAIN-02-r1-postrun.png | raw/CO-CHAIN-02/round1-conversation.json |
| CO-CHAIN-02#r2 | FAIL | 39f621c7-9c89-4870-a297-b88bb5fc6b52 | raw/CO-CHAIN-02/round2.json | 事后复核: shots/CO-CHAIN-02-r2-postrun.png | raw/CO-CHAIN-02/round2-conversation.json |
| CO-CHAIN-03#r1 | FAIL | 8364ac30-2ddd-420e-bac1-9557e3266fdf | raw/CO-CHAIN-03/round1.json | 事后复核: shots/CO-CHAIN-03-r1-postrun.png | raw/CO-CHAIN-03/round1-conversation.json |
| CO-CHAIN-03#r2 | BLOCKED | fee62123-35ac-43b3-9949-9f3d8e682fb6 | raw/CO-CHAIN-03/round2.json | 事后复核: shots/CO-CHAIN-03-r2-postrun.png | raw/CO-CHAIN-03/round2-conversation.json |
| CO-CHAIN-04#r1 | FAIL | e1ea15c1-0872-4ec3-a388-770fb435bf57 | raw/CO-CHAIN-04/round1.json | 事后复核: shots/CO-CHAIN-04-r1-postrun.png | raw/CO-CHAIN-04/round1-conversation.json |
| CO-CHAIN-04#r2 | FAIL | 58de83d7-12fd-4be3-8356-ef7664754790 | raw/CO-CHAIN-04/round2.json | 事后复核: shots/CO-CHAIN-04-r2-postrun.png | raw/CO-CHAIN-04/round2-conversation.json |
| CO-COMP-01#r1 | FAIL | cc6a47b6-f7c0-4c93-9851-7f21da8311c2 | raw/CO-COMP-01/round1.json | shots/CO-COMP-01-r1-final.png<br>事后复核: /Users/wangchao/nexus-qa/docs/evidence/orchestration-36-023145d/shots/CO-COMP-01-r1-final.png | raw/CO-COMP-01/round1-conversation.json |
| CO-COMP-01#r2 | FAIL | 5645ec05-95c7-477f-a00d-54ece6dc00e0 | raw/CO-COMP-01/round2.json | shots/CO-COMP-01-r2-final.png<br>事后复核: /Users/wangchao/nexus-qa/docs/evidence/orchestration-36-023145d/shots/CO-COMP-01-r2-final.png | raw/CO-COMP-01/round2-conversation.json |
| CO-COMP-02#r1 | BLOCKED | 3b3e320e-f852-4818-b7cf-ddc6072193e9 | raw/CO-COMP-02/round1.json | shots/CO-COMP-02-r1-turn1-incomplete.png<br>shots/CO-COMP-02-r1-final.png<br>事后复核: /Users/wangchao/nexus-qa/docs/evidence/orchestration-36-023145d/shots/CO-COMP-02-r1-turn1-incomplete.png | raw/CO-COMP-02/round1-conversation.json |
| CO-COMP-02#r2 | BLOCKED | 89c54810-5ab1-4f4c-a584-3f3859b5abb2 | raw/CO-COMP-02/round2.json | shots/CO-COMP-02-r2-turn1-incomplete.png<br>shots/CO-COMP-02-r2-final.png<br>事后复核: /Users/wangchao/nexus-qa/docs/evidence/orchestration-36-023145d/shots/CO-COMP-02-r2-turn1-incomplete.png | raw/CO-COMP-02/round2-conversation.json |
| CO-COMP-03#r1 | FAIL | 45fd244f-1b50-4c4a-abd5-5455d9cb7673 | raw/CO-COMP-03/round1.json | shots/CO-COMP-03-r1-turn4-incomplete.png<br>shots/CO-COMP-03-r1-final.png<br>事后复核: /Users/wangchao/nexus-qa/docs/evidence/orchestration-36-023145d/shots/CO-COMP-03-r1-turn4-incomplete.png | raw/CO-COMP-03/round1-conversation.json |
| CO-COMP-03#r2 | FAIL | 4ed5ab2c-1015-4e51-8bc7-47f69ef7ee90 | raw/CO-COMP-03/round2.json | 事后复核: shots/CO-COMP-03-r2-postrun.png | raw/CO-COMP-03/round2-conversation.json |
| CO-COMP-04#r1 | FAIL | 59c78ad0-4a8d-418f-9f33-b71349342ffd | raw/CO-COMP-04/round1.json | 事后复核: shots/CO-COMP-04-r1-postrun.png | raw/CO-COMP-04/round1-conversation.json |
| CO-COMP-04#r2 | FAIL | 1c27b636-9028-4fea-aa31-cfdf86ebb2de | raw/CO-COMP-04/round2.json | 事后复核: shots/CO-COMP-04-r2-postrun.png | raw/CO-COMP-04/round2-conversation.json |
| CO-COMP-05#r1 | BLOCKED | 554d03fb-8f79-4e2e-8be8-17d420203b41 | raw/CO-COMP-05/round1.json | 事后复核: shots/CO-COMP-05-r1-postrun.png | raw/CO-COMP-05/round1-conversation.json |
| CO-COMP-05#r2 | BLOCKED | d7ddb253-3dd7-476e-b18f-6c139ab4240f | raw/CO-COMP-05/round2.json | 事后复核: shots/CO-COMP-05-r2-postrun.png | raw/CO-COMP-05/round2-conversation.json |
| CO-CROSS-01#r1 | BLOCKED | 8f24e13d-51fe-4869-b0be-054a86b0e01e | raw/CO-CROSS-01/round1.json | 事后复核: shots/CO-CROSS-01-r1-postrun.png | raw/CO-CROSS-01/round1-conversation.json |
| CO-CROSS-01#r2 | BLOCKED | 038357e9-b410-412f-be6b-897411ead957 | raw/CO-CROSS-01/round2.json | 事后复核: shots/CO-CROSS-01-r2-postrun.png | raw/CO-CROSS-01/round2-conversation.json |
| CO-CROSS-02#r1 | FAIL | 73e114f0-0855-4388-a78d-751f0277c578 | raw/CO-CROSS-02/round1.json | 事后复核: shots/CO-CROSS-02-r1-postrun.png | raw/CO-CROSS-02/round1-conversation.json |
| CO-CROSS-02#r2 | FAIL | 9e1df585-45a2-41e6-afdc-f3f909ad73aa | raw/CO-CROSS-02/round2.json | 事后复核: shots/CO-CROSS-02-r2-postrun.png | raw/CO-CROSS-02/round2-conversation.json |
| CO-CROSS-03#r1 | BLOCKED | 8f678e4f-5e67-45ab-b348-35bbf8493e32 | raw/CO-CROSS-03/round1.json | 事后复核: shots/CO-CROSS-03-r1-postrun.png | raw/CO-CROSS-03/round1-conversation.json |
| CO-CROSS-03#r2 | FAIL | d1f5dd21-3cf0-493f-b2bc-df681b8d2899 | raw/CO-CROSS-03/round2.json | 事后复核: shots/CO-CROSS-03-r2-postrun.png | raw/CO-CROSS-03/round2-conversation.json |
| CO-CROSS-04#r1 | FAIL | e6f04d1a-5734-4ff4-add6-4a492868d5f7 | raw/CO-CROSS-04/round1.json | 事后复核: shots/CO-CROSS-04-r1-postrun.png | raw/CO-CROSS-04/round1-conversation.json |
| CO-CROSS-04#r2 | FAIL | b66db864-7145-44b5-bc40-7bc3a7d825f9 | raw/CO-CROSS-04/round2.json | 事后复核: shots/CO-CROSS-04-r2-postrun.png | raw/CO-CROSS-04/round2-conversation.json |
| CO-CROSS-05#r1 | FAIL | 01c9e47b-d584-43c9-823e-fe39f0d60dfe | raw/CO-CROSS-05/round1.json | 事后复核: shots/CO-CROSS-05-r1-postrun.png | raw/CO-CROSS-05/round1-conversation.json |
| CO-CROSS-05#r2 | FAIL | 4371214b-d31d-4d28-ac6e-2b234b4320b1 | raw/CO-CROSS-05/round2.json | 事后复核: shots/CO-CROSS-05-r2-postrun.png | raw/CO-CROSS-05/round2-conversation.json |
| CO-DELIV-01#r1 | FAIL | 8dd96743-4d11-40f5-a3ef-ac783e9af676 | raw/CO-DELIV-01/round1.json | 事后复核: shots/CO-DELIV-01-r1-postrun.png | raw/CO-DELIV-01/round1-conversation.json |
| CO-DELIV-01#r2 | BLOCKED | 4b5a891a-6473-4983-9089-9ec06baa8298 | raw/CO-DELIV-01/round2.json | 事后复核: shots/CO-DELIV-01-r2-postrun.png | raw/CO-DELIV-01/round2-conversation.json |
| CO-DELIV-02#r1 | FAIL | 8c2b2b3c-6ad7-4c20-a9a6-86ac46151b02 | raw/CO-DELIV-02/round1.json | 事后复核: shots/CO-DELIV-02-r1-postrun.png | raw/CO-DELIV-02/round1-conversation.json |
| CO-DELIV-02#r2 | FAIL | b0bfe4b7-1a0a-4a18-b7c4-1a033dc3eb2c | raw/CO-DELIV-02/round2.json | 事后复核: shots/CO-DELIV-02-r2-postrun.png | raw/CO-DELIV-02/round2-conversation.json |
| CO-PERM-01#r1 | FAIL | df666324-d6f2-43bf-ad47-f702ea4fece4 | raw/CO-PERM-01/round1.json | 事后复核: shots/CO-PERM-01-r1-postrun.png | raw/CO-PERM-01/round1-conversation.json |
| CO-PERM-01#r2 | FAIL | dc6f1027-d231-4478-8ccb-65795587ea94 | raw/CO-PERM-01/round2.json | 事后复核: shots/CO-PERM-01-r2-postrun.png | raw/CO-PERM-01/round2-conversation.json |
| CO-PERM-02#r1 | FAIL | e1f234ea-be2e-4f9e-a88d-15ab1199be42 | raw/CO-PERM-02/round1.json | 事后复核: shots/CO-PERM-02-r1-postrun.png | raw/CO-PERM-02/round1-conversation.json |
| CO-PERM-02#r2 | BLOCKED | ad16f7e7-a207-48ef-abca-129221b09f1e | raw/CO-PERM-02/round2.json | 事后复核: shots/CO-PERM-02-r2-postrun.png | raw/CO-PERM-02/round2-conversation.json |
| CO-PERM-03#r1 | FAIL | 4ba94e2f-51e1-4ae2-9c0b-c343f9a7040c | raw/CO-PERM-03/round1.json | 事后复核: shots/CO-PERM-03-r1-postrun.png | raw/CO-PERM-03/round1-conversation.json |
| CO-PERM-03#r2 | FAIL | cecb1c13-c432-4866-83b0-a7d8cf3c50e1 | raw/CO-PERM-03/round2.json | 事后复核: shots/CO-PERM-03-r2-postrun.png | raw/CO-PERM-03/round2-conversation.json |
| CO-RECOVER-01#r1 | FAIL | b16d6ab1-ce55-461d-aae0-93e0ec82d48a | raw/CO-RECOVER-01/round1.json | 事后复核: shots/CO-RECOVER-01-r1-postrun.png | raw/CO-RECOVER-01/round1-conversation.json |
| CO-RECOVER-01#r2 | FAIL | d39cbdcf-3bce-46a5-b917-b2a8dee21690 | raw/CO-RECOVER-01/round2.json | 事后复核: shots/CO-RECOVER-01-r2-postrun.png | raw/CO-RECOVER-01/round2-conversation.json |
| CO-RECOVER-02#r1 | FAIL | b3e433eb-37bb-4d95-b3d3-f48ef7b33ed1 | raw/CO-RECOVER-02/round1.json | 事后复核: shots/CO-RECOVER-02-r1-postrun.png | raw/CO-RECOVER-02/round1-conversation.json |
| CO-RECOVER-02#r2 | FAIL | c28c203e-b0ad-4ed1-a0be-2262b3f99b44 | raw/CO-RECOVER-02/round2.json | 事后复核: shots/CO-RECOVER-02-r2-postrun.png | raw/CO-RECOVER-02/round2-conversation.json |
| CO-RECOVER-03#r1 | BLOCKED | 9378f04a-b689-4cd7-bf08-9f9965363bae | raw/CO-RECOVER-03/round1.json | 事后复核: shots/CO-RECOVER-03-r1-postrun.png | raw/CO-RECOVER-03/round1-conversation.json |
| CO-RECOVER-03#r2 | BLOCKED | ec6b462a-6efb-44d4-83bb-3e49d5f1d7a6 | raw/CO-RECOVER-03/round2.json | 事后复核: shots/CO-RECOVER-03-r2-postrun.png | raw/CO-RECOVER-03/round2-conversation.json |
| CO-RECOVER-04#r1 | BLOCKED | 9dad6d34-81b2-492d-8258-4374ffcd418a | raw/CO-RECOVER-04/round1.json | 事后复核: shots/CO-RECOVER-04-r1-postrun.png | raw/CO-RECOVER-04/round1-conversation.json |
| CO-RECOVER-04#r2 | BLOCKED | 2376e5da-ad7a-49c1-8b48-1570cfa1d836 | raw/CO-RECOVER-04/round2.json | 事后复核: shots/CO-RECOVER-04-r2-postrun.png | raw/CO-RECOVER-04/round2-conversation.json |
| CO-SHIFT-01#r1 | FAIL | b0a1bd7f-cd3e-426c-bd81-5e080b47d19a | raw/CO-SHIFT-01/round1.json | 事后复核: shots/CO-SHIFT-01-r1-postrun.png | raw/CO-SHIFT-01/round1-conversation.json |
| CO-SHIFT-01#r2 | FAIL | 7a142365-29ba-4d60-a6bc-08c70b3cfcd0 | raw/CO-SHIFT-01/round2.json | 事后复核: shots/CO-SHIFT-01-r2-postrun.png | raw/CO-SHIFT-01/round2-conversation.json |
| CO-SHIFT-02#r1 | FAIL | feef3ac8-6f23-4c79-9952-2d812cca346a | raw/CO-SHIFT-02/round1.json | 事后复核: shots/CO-SHIFT-02-r1-postrun.png | raw/CO-SHIFT-02/round1-conversation.json |
| CO-SHIFT-02#r2 | FAIL | eb27ef5a-8cb5-43fb-b5dd-dec432e8009d | raw/CO-SHIFT-02/round2.json | 事后复核: shots/CO-SHIFT-02-r2-postrun.png | raw/CO-SHIFT-02/round2-conversation.json |
| CO-SHIFT-03#r1 | FAIL | c3def02e-84c9-4b7d-b37e-9377a92008f9 | raw/CO-SHIFT-03/round1.json | 事后复核: shots/CO-SHIFT-03-r1-postrun.png | raw/CO-SHIFT-03/round1-conversation.json |
| CO-SHIFT-03#r2 | FAIL | 5bc547ca-94bf-482b-8a33-e7bfaf7dfde0 | raw/CO-SHIFT-03/round2.json | 事后复核: shots/CO-SHIFT-03-r2-postrun.png | raw/CO-SHIFT-03/round2-conversation.json |
| CO-SHIFT-04#r1 | BLOCKED | 75dd9507-2ede-498d-8613-b8e7b9afb96b | raw/CO-SHIFT-04/round1.json | 事后复核: shots/CO-SHIFT-04-r1-postrun.png | raw/CO-SHIFT-04/round1-conversation.json |
| CO-SHIFT-04#r2 | PASS | 4da1c051-1e3f-400d-9f00-68deda762ce4 | raw/CO-SHIFT-04/round2.json | 事后复核: shots/CO-SHIFT-04-r2-postrun.png | raw/CO-SHIFT-04/round2-conversation.json |
| CS-SIMPLE-01#r1 | PASS | 4c354e3d-e9c7-4d44-9f70-4c969a47d9b1 | raw/CS-SIMPLE-01/round1.json | shots/CS-SIMPLE-01-r1-final.png | raw/CS-SIMPLE-01/round1-conversation.json |
| CS-SIMPLE-01#r2 | PASS | 729beccc-6b87-4c91-a90a-dc02a12b956e | raw/CS-SIMPLE-01/round2.json | shots/CS-SIMPLE-01-r2-final.png | raw/CS-SIMPLE-01/round2-conversation.json |
| CS-SIMPLE-02#r1 | PASS | f7505914-55a4-4a3c-83ad-3e4236cc7c72 | raw/CS-SIMPLE-02/round1.json | shots/CS-SIMPLE-02-r1-final.png | raw/CS-SIMPLE-02/round1-conversation.json |
| CS-SIMPLE-02#r2 | PASS | feff667f-b6ee-4825-b877-f0681cbe68d9 | raw/CS-SIMPLE-02/round2.json | shots/CS-SIMPLE-02-r2-final.png | raw/CS-SIMPLE-02/round2-conversation.json |
| CS-SIMPLE-03#r1 | FAIL | 4a87be5a-6b44-4646-8ed5-68d084c5a7dd | raw/CS-SIMPLE-03/round1.json | shots/CS-SIMPLE-03-r1-final.png | raw/CS-SIMPLE-03/round1-conversation.json |
| CS-SIMPLE-03#r2 | FAIL | 034831aa-5076-448c-8580-1f31decd2fcd | raw/CS-SIMPLE-03/round2.json | shots/CS-SIMPLE-03-r2-final.png | raw/CS-SIMPLE-03/round2-conversation.json |
| CS-SIMPLE-04#r1 | FAIL | 69394de3-a9c8-4f7e-83f4-4db8f60a80c2 | raw/CS-SIMPLE-04/round1.json | shots/CS-SIMPLE-04-r1-final.png | raw/CS-SIMPLE-04/round1-conversation.json |
| CS-SIMPLE-04#r2 | FAIL | 8b7090e0-85b1-4658-8832-042c520353f4 | raw/CS-SIMPLE-04/round2.json | shots/CS-SIMPLE-04-r2-final.png | raw/CS-SIMPLE-04/round2-conversation.json |
| CS-SIMPLE-05#r1 | PASS | c93cdb88-39c9-4426-9afd-e7a91b873d27 | raw/CS-SIMPLE-05/round1.json | shots/CS-SIMPLE-05-r1-final.png | raw/CS-SIMPLE-05/round1-conversation.json |
| CS-SIMPLE-05#r2 | PASS | bdead163-12e8-4100-ae03-895885f11f5a | raw/CS-SIMPLE-05/round2.json | shots/CS-SIMPLE-05-r2-final.png | raw/CS-SIMPLE-05/round2-conversation.json |
| CS-SIMPLE-06#r1 | PASS | 7e59a795-9b07-4606-9329-2bf1c74e39a4 | raw/CS-SIMPLE-06/round1.json | shots/CS-SIMPLE-06-r1-final.png | raw/CS-SIMPLE-06/round1-conversation.json |
| CS-SIMPLE-06#r2 | PASS | c2af7e66-ecb3-4011-8c24-4d8b87bf61c5 | raw/CS-SIMPLE-06/round2.json | shots/CS-SIMPLE-06-r2-final.png | raw/CS-SIMPLE-06/round2-conversation.json |
