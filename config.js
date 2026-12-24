/**
 * 臺北市政府地政局「智慧輿情戰情室」前端全域設定（v4.17：6 地所改主辦＋免派案統一＋外掛三合一前置研析小幫手）
 */
window.WARROOM_CONFIG = {
  // 貼上你的 GAS Web App 網址（結尾為 /exec）
  GAS_API_URL: 'https://script.google.com/macros/s/AKfycbxjUnDNNgP_YmYCPZcepWWzXrRW39JjYfPnkAhRb8RR2_GW5t1X4wcBpBPh3KJs0k75FQ/exec',

  // 三合一前置研析小幫手（Canvas 免 Key 外掛版）固定分享網址
  HELPER_CANVAS_URL: 'https://share.gemini.google/yo7YZkFCVzWq',

  // 局本部與開發總隊
  CORE_UNITS: [
    '測繪科', '登記科', '交易科', '地價科', '地用科', '開發科', '開發總隊'
  ],

  // 六大地政事務所（v4.10 起可任主辦或協辦）
  LAND_OFFICES: [
    '松山地政', '古亭地政', '建成地政', '士林地政', '中山地政', '大安地政', '待確認地所'
  ],

  // 完整合法主辦單位選單（局本部 6 科＋開發總隊＋6 大地所＋免派案）
  MAIN_UNITS: [
    '測繪科', '登記科', '交易科', '地價科', '地用科', '開發科', '開發總隊',
    '松山地政', '古亭地政', '建成地政', '士林地政', '中山地政', '大安地政',
    '免派案（趨勢參考）'
  ],

  // 來源類型選單
  SOURCE_TYPES: [
    '每日輿情', '電視輿情', '網路新聞', 'Threads', 'Threads議員', 'FB議員粉專', '市議會', 'LINE網址收案', '長官交辦', '科內交辦'
  ]
};
