# 如何把这个文件夹推到 GitHub（你自己操作）

这个 `airbnb-listing-ranking/` 文件夹已经是干净、可直接上传的状态。下面是一步步的命令。

## 0. 上传前最后确认（1 分钟）
- 打开 `LICENSE`，把 `<YOUR NAME>` 换成你的名字。
- 打开 `report/final_report.pdf` 翻到第 1 页，确认学号已经看不到（已做技术脱敏，文本层也删了）。
- 如果不想公开原始爬取的评论数据，删掉 `data/step1_review_dataset.jsonl` 即可（README 里已说明数据来源）。

## 1. 在 GitHub 上建一个空仓库
在 github.com 点 **New repository**：
- 名字建议：`airbnb-listing-ranking`
- 选 **Public**
- **不要**勾选 "Add a README / .gitignore / license"（本地已经有了）

建好后复制它给你的仓库地址，形如 `https://github.com/你的用户名/airbnb-listing-ranking.git`。

## 2. 在本地初始化并推送
在终端里 `cd` 进这个文件夹，然后：

```bash
git init
git add .
git commit -m "Airbnb listing ranking from review text (TextCNN + BiLSTM)"
git branch -M main
git remote add origin https://github.com/你的用户名/airbnb-listing-ranking.git
git push -u origin main
```

如果推送时提示要登录，用 GitHub 的用户名 + **Personal Access Token**（不是密码）。
Token 在 GitHub → Settings → Developer settings → Personal access tokens 里生成。

## 3. 完成
刷新仓库页面，README 会自动渲染，里面的架构图和结果图也会显示出来。

---

### 已经为你做过的清理
- 只保留了**第二版（最终版）**模型：代码 + 一套完整、可复现的结果（已用代码重跑生成，指标与原版一致）。第一版、course_labs、报告的早期 PDF、中英文草稿 docx、LaTeX 源码都没有放进来。
- 代码脱敏：删掉了硬编码的本机绝对路径（含用户名的 `C:\Users\...` 形式）（改成相对路径 / 环境变量）；爬虫里的 API key 改成从环境变量读取，仓库里不含任何密钥字符串。
- 报告 PDF：三个学号已做技术脱敏（连文本层一起移除）。
- 附了 README、requirements.txt、.gitignore、LICENSE。
