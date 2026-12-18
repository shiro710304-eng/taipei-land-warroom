/**
 * 臺北市政府地政局「智慧輿情戰情室」前端全域設定
 */
window.WARROOM_CONFIG = {
  // 貼上你的 GAS Web App 網址（結尾為 /exec）
  GAS_API_URL: 'https://script.google.com/macros/s/AKfycbxjUnDNNgP_YmYCPZcepWWzXrRW39JjYfPnkAhRb8RR2_GW5t1X4wcBpBPh3KJs0k75FQ/exec',

  // 局本部與開發總隊（主辦單位選單）
  MAIN_UNITS: [
    '測繪科', '登記科', '交易科', '地價科', '地用科', '開發科', '開發總隊', '不強派（市場感嘆）'
  ],

  // 六大地政事務所（協辦單位選單）
  LAND_OFFICES: [
    '松山地政', '古亭地政', '建成地政', '士林地政', '中山地政', '大安地政', '待確認地所'
  ],

  // 來源類型選單
  SOURCE_TYPES: [
    '每日輿情', '電視輿情', '網路新聞', 'Threads', 'FB議員粉專', '市議會'
  ]
};