"""The bundled demo corpus.

Everything in this file is fictional sample data: invented products, invented
policies, invented numbers. Replace it with your own notes and documents, or
point the store at a JSON file with the same shape.
"""

DEMO_CORPUS = {
    "version": "demo-1",
    "docs": [
        {
            "doc_id": "product:HL-01",
            "chunk_index": 0,
            "title": "Lumina Halo HL-01 空氣清淨機 規格摘要",
            "url": "https://example.com/docs/lumina-halo-hl-01",
            "source": "product",
            "doc_type": "product",
            "category": "spec",
            "text": "Lumina Halo HL-01 是桌上型空氣清淨機，適用面積 15 到 25 坪。"
                    "機身高度 48 公分，重量 3.2 公斤。噪音在最低檔約 24 分貝。"
                    "控制面板有四段風速與三段過濾指示燈。",
        },
        {
            "doc_id": "product:HL-01",
            "chunk_index": 1,
            "title": "Lumina Halo HL-01 空氣清淨機 規格摘要",
            "url": "https://example.com/docs/lumina-halo-hl-01",
            "source": "product",
            "doc_type": "product",
            "category": "maintenance",
            "text": "HL-01 的濾網型號是 HLP-13，官方建議每 6 個月或累積運轉 3000 小時"
                    "更換一次。風道清潔可以用軟刷配合吸塵器，不要用水直接沖洗面板。",
        },
        {
            "doc_id": "product:EQ-01",
            "chunk_index": 0,
            "title": "Lumina Echo EQ-01 智慧音箱 使用說明",
            "url": "https://example.com/docs/lumina-echo-eq-01",
            "source": "product",
            "doc_type": "product",
            "category": "manual",
            "text": "EQ-01 支援藍牙 5.3 與 Wi-Fi 6，可以設定三組鬧鐘。語音助理的喚醒詞"
                    "預設是「Echo 小Echo」，在設定頁可以改成自己習慣的說法。",
        },
        {
            "doc_id": "product:EQ-01",
            "chunk_index": 1,
            "title": "Lumina Echo EQ-01 智慧音箱 使用說明",
            "url": "https://example.com/docs/lumina-echo-eq-01",
            "source": "product",
            "doc_type": "product",
            "category": "manual",
            "text": "EQ-01 在沒有網路的狀態下，仍然可以用藍牙播放手機內的音樂，但語音"
                    "助理的查詢功能會停用。麥克風可以用底部小孔重置。",
        },
        {
            "doc_id": "faq:delivery",
            "chunk_index": 0,
            "title": "配送與保固常見問題",
            "url": "https://example.com/faq/delivery",
            "source": "faq",
            "doc_type": "faq",
            "category": "logistics",
            "text": "一般地區出貨後約 2 到 4 個工作天送達。離島與山區另加 2 到 3 天。"
                    "主機保固一年，濾網屬消耗品不列入保固。收到貨 7 天內可以申請退貨，"
                    "配件需保持完整。",
        },
        {
            "doc_id": "policy:privacy",
            "chunk_index": 0,
            "title": "隱私權政策摘要",
            "url": "https://example.com/policies/privacy",
            "source": "policy",
            "doc_type": "policy",
            "category": "policy",
            "text": "裝置本機只保存語音喚醒紀錄 30 天，不會上傳原始音訊。App 的診斷"
                    "資料可以隨時在設定頁清除。帳號資料儲存在區域資料中心。",
        },
        {
            "doc_id": "guide:setup",
            "chunk_index": 0,
            "title": "HL-01 快速安裝指引",
            "url": "https://example.com/guides/hl-01-setup",
            "source": "guide",
            "doc_type": "guide",
            "category": "howto",
            "text": "開箱後先裝上 HLP-13 濾網，蓋子對準卡榫往下壓到聽見一聲卡榫聲。"
                    "接著插電，等面板三段指示燈依序亮起約 20 秒就完成初始化。",
        },
        {
            "doc_id": "code:helper",
            "chunk_index": 0,
            "title": "內部匯出工具程式碼",
            "url": "https://example.com/internal/export-helper",
            "source": "internal",
            "doc_type": "code",
            "category": "code",
            "text": "function exportRows(rows) { return rows.map(r => "
                    "Object.entries(r).map(([k, v]) => `${k}=${v}`).join(';')).join('\\n'); }",
        },
        {
            "doc_id": "story:fiction",
            "chunk_index": 0,
            "title": "短篇故事片段",
            "url": "https://example.com/library/story-07",
            "source": "library",
            "doc_type": "fiction",
            "category": "story",
            "text": "他把最後一張船票折成四折，放進左邊口袋，那裡已經有三張了。"
                    "船還沒來，霧先散了。",
        },
    ],
    "memories": [
        {
            "id": "note-0001",
            "agent": "assistant",
            "text": "使用者偏好：回答用繁體中文，句子短一點，數字與條件要照原文說法，"
                    "不要改寫成另一個意思。",
        },
        {
            "id": "note-0002",
            "agent": "assistant",
            "text": "HL-01 濾網型號是 HLP-13，官方建議每 6 個月或累積運轉 3000 小時"
                    "更換一次。",
        },
        {
            "id": "note-0003",
            "agent": "assistant",
            "text": "配送到府約 2 到 4 個工作天，離島與山區另加 2 到 3 天。",
        },
        {
            "id": "note-0004",
            "agent": "assistant",
            "text": "使用者之前問過 EQ-01 沒有網路時能不能用語音指令，結論是不能，"
                    "只能藍牙播放。",
        },
        {
            "id": "note-0005",
            "agent": "assistant",
            "text": "使用者不想收到促銷信件，行銷信件一律略過。",
        },
    ],
}
