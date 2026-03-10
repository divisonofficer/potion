export const NAVER_FONT_LICENSE = {
  license_name: 'NAVER 나눔글꼴 라이선스',
  license_url:
    'https://help.naver.com/support/contents/contents.help?serviceNo=1074&categoryNo=3497',
  source_url: 'https://hangeul.naver.com/font',
  commercial_use_allowed: true,
  app_bundle_allowed: true,
  web_bundle_allowed: true,
}

export const fontCatalog = [
  {
    id: 'body.gang-bujangnim',
    display_name: '강부장님체',
    category: 'body',
    source_url: 'https://ssl.pstatic.net/static/clova/service/clova_ai/event/handwriting/download/나눔손글씨 강부장님체.ttf',
    ...NAVER_FONT_LICENSE,
    font_files: [
      {
        asset_path: '/fonts/naver/NanumGangBuJangNimCe.ttf',
        android_asset_path: 'fonts/NanumGangBuJangNimCe.ttf',
        original_file_name: '나눔손글씨 강부장님체.ttf',
        format: 'truetype',
        weight: 400,
        style: 'normal',
      },
    ],
    css_font_family: '"NanumGangBuJangNimCe", "Nanum Pen Script", cursive',
  },
  {
    id: 'body.goryeo',
    display_name: '고려글꼴',
    category: 'body',
    source_url: 'https://ssl.pstatic.net/static/clova/service/clova_ai/event/handwriting/download/나눔손글씨 고려글꼴.ttf',
    ...NAVER_FONT_LICENSE,
    font_files: [
      {
        asset_path: '/fonts/naver/NanumGoRyeoGeurGgor.ttf',
        android_asset_path: 'fonts/NanumGoRyeoGeurGgor.ttf',
        original_file_name: '나눔손글씨 고려글꼴.ttf',
        format: 'truetype',
        weight: 400,
        style: 'normal',
      },
    ],
    css_font_family: '"NanumGoRyeoGeurGgor", "Nanum Pen Script", cursive',
  },
  {
    id: 'body.neurit',
    display_name: '느릿느릿체',
    category: 'body',
    source_url: 'https://ssl.pstatic.net/static/clova/service/clova_ai/event/handwriting/download/나눔손글씨 느릿느릿체.ttf',
    ...NAVER_FONT_LICENSE,
    font_files: [
      {
        asset_path: '/fonts/naver/NanumNeuRisNeuRisCe.ttf',
        android_asset_path: 'fonts/NanumNeuRisNeuRisCe.ttf',
        original_file_name: '나눔손글씨 느릿느릿체.ttf',
        format: 'truetype',
        weight: 400,
        style: 'normal',
      },
    ],
    css_font_family: '"NanumNeuRisNeuRisCe", "Nanum Pen Script", cursive',
  },
  {
    id: 'title.garam-yeonkkot',
    display_name: '가람연꽃',
    category: 'title',
    source_url: 'https://ssl.pstatic.net/static/clova/service/clova_ai/event/handwriting/download/나눔손글씨 가람연꽃.ttf',
    ...NAVER_FONT_LICENSE,
    font_files: [
      {
        asset_path: '/fonts/naver/NanumGaRamYeonGgoc.ttf',
        android_asset_path: 'fonts/NanumGaRamYeonGgoc.ttf',
        original_file_name: '나눔손글씨 가람연꽃.ttf',
        format: 'truetype',
        weight: 400,
        style: 'normal',
      },
    ],
    css_font_family: '"NanumGaRamYeonGgoc", "Nanum Pen Script", cursive',
  },
  {
    id: 'title.galmaetgeul',
    display_name: '갈맷글',
    category: 'title',
    source_url: 'https://ssl.pstatic.net/static/clova/service/clova_ai/event/handwriting/download/나눔손글씨 갈맷글.ttf',
    ...NAVER_FONT_LICENSE,
    font_files: [
      {
        asset_path: '/fonts/naver/NanumGarMaesGeur.ttf',
        android_asset_path: 'fonts/NanumGarMaesGeur.ttf',
        original_file_name: '나눔손글씨 갈맷글.ttf',
        format: 'truetype',
        weight: 400,
        style: 'normal',
      },
    ],
    css_font_family: '"NanumGarMaesGeur", "Nanum Pen Script", cursive',
  },
  {
    id: 'title.gang-inhan-wiro',
    display_name: '강인한 위로',
    category: 'title',
    source_url: 'https://ssl.pstatic.net/static/clova/service/clova_ai/event/handwriting/download_220208/NanumGangInHanWiRo.ttf',
    ...NAVER_FONT_LICENSE,
    font_files: [
      {
        asset_path: '/fonts/naver/NanumGangInHanWiRo.ttf',
        android_asset_path: 'fonts/NanumGangInHanWiRo.ttf',
        original_file_name: 'NanumGangInHanWiRo.ttf',
        format: 'truetype',
        weight: 400,
        style: 'normal',
      },
    ],
    css_font_family: '"NanumGangInHanWiRo", "Nanum Pen Script", cursive',
  },
  {
    id: 'handwriting.nanum-pen',
    display_name: '나눔손글씨 펜',
    category: 'handwriting',
    source_url: 'https://hangeul.naver.com/hangeul_static/webfont/zips/nanum-all_new.zip',
    ...NAVER_FONT_LICENSE,
    font_files: [
      {
        asset_path: '/fonts/naver/NanumPen.ttf',
        android_asset_path: 'fonts/NanumPen.ttf',
        original_file_name: 'NanumPen.ttf',
        format: 'truetype',
        weight: 400,
        style: 'normal',
      },
    ],
    css_font_family: '"Nanum Pen Script", cursive',
  },
  {
    id: 'handwriting.nanum-brush',
    display_name: '나눔손글씨 붓',
    category: 'handwriting',
    source_url: 'https://hangeul.naver.com/hangeul_static/webfont/zips/nanum-all_new.zip',
    ...NAVER_FONT_LICENSE,
    font_files: [
      {
        asset_path: '/fonts/naver/NanumBrush.ttf',
        android_asset_path: 'fonts/NanumBrush.ttf',
        original_file_name: 'NanumBrush.ttf',
        format: 'truetype',
        weight: 400,
        style: 'normal',
      },
    ],
    css_font_family: '"Nanum Brush Script", cursive',
  },
  {
    id: 'handwriting.sea',
    display_name: '세아체',
    category: 'handwriting',
    source_url: 'https://ssl.pstatic.net/static/clova/service/clova_ai/event/handwriting/download/나눔손글씨 세아체.ttf',
    ...NAVER_FONT_LICENSE,
    font_files: [
      {
        asset_path: '/fonts/naver/NanumSeACe.ttf',
        android_asset_path: 'fonts/NanumSeACe.ttf',
        original_file_name: '나눔손글씨 세아체.ttf',
        format: 'truetype',
        weight: 400,
        style: 'normal',
      },
    ],
    css_font_family: '"NanumSeACe", "Nanum Pen Script", cursive',
  },
  {
    id: 'handwriting.dahaeng',
    display_name: '다행체',
    category: 'handwriting',
    source_url: 'https://ssl.pstatic.net/static/clova/service/clova_ai/event/handwriting/download/나눔손글씨 다행체.ttf',
    ...NAVER_FONT_LICENSE,
    font_files: [
      {
        asset_path: '/fonts/naver/NanumDaHaengCe.ttf',
        android_asset_path: 'fonts/NanumDaHaengCe.ttf',
        original_file_name: '나눔손글씨 다행체.ttf',
        format: 'truetype',
        weight: 400,
        style: 'normal',
      },
    ],
    css_font_family: '"NanumDaHaengCe", "Nanum Pen Script", cursive',
  },
  {
    id: 'handwriting.gyuri-diary',
    display_name: '규리의 일기',
    category: 'handwriting',
    source_url: 'https://ssl.pstatic.net/static/clova/service/clova_ai/event/handwriting/download/나눔손글씨 규리의 일기.ttf',
    ...NAVER_FONT_LICENSE,
    font_files: [
      {
        asset_path: '/fonts/naver/NanumGyuRiEuiIrGi.ttf',
        android_asset_path: 'fonts/NanumGyuRiEuiIrGi.ttf',
        original_file_name: '나눔손글씨 규리의 일기.ttf',
        format: 'truetype',
        weight: 400,
        style: 'normal',
      },
    ],
    css_font_family: '"NanumGyuRiEuiIrGi", "Nanum Pen Script", cursive',
  },
  {
    id: 'handwriting.kkeuteumeori',
    display_name: '끄트머리체',
    category: 'handwriting',
    source_url: 'https://ssl.pstatic.net/static/clova/service/clova_ai/event/handwriting/download/나눔손글씨 끄트머리체.ttf',
    ...NAVER_FONT_LICENSE,
    font_files: [
      {
        asset_path: '/fonts/naver/NanumGgeuTeuMeoRiCe.ttf',
        android_asset_path: 'fonts/NanumGgeuTeuMeoRiCe.ttf',
        original_file_name: '나눔손글씨 끄트머리체.ttf',
        format: 'truetype',
        weight: 400,
        style: 'normal',
      },
    ],
    css_font_family: '"NanumGgeuTeuMeoRiCe", "Nanum Pen Script", cursive',
  },
  {
    id: 'memo.ddarege-eommaga',
    display_name: '딸에게 엄마가',
    category: 'memo',
    source_url: 'https://ssl.pstatic.net/static/clova/service/clova_ai/event/handwriting/download/나눔손글씨 딸에게 엄마가.ttf',
    ...NAVER_FONT_LICENSE,
    font_files: [
      {
        asset_path: '/fonts/naver/NanumDdarEGeEomMaGa.ttf',
        android_asset_path: 'fonts/NanumDdarEGeEomMaGa.ttf',
        original_file_name: '나눔손글씨 딸에게 엄마가.ttf',
        format: 'truetype',
        weight: 400,
        style: 'normal',
      },
    ],
    css_font_family: '"NanumDdarEGeEomMaGa", "Nanum Pen Script", cursive',
  },
  {
    id: 'memo.namu-jeongwon',
    display_name: '나무정원',
    category: 'memo',
    source_url: 'https://ssl.pstatic.net/static/clova/service/clova_ai/event/handwriting/download/나눔손글씨 나무정원.ttf',
    ...NAVER_FONT_LICENSE,
    font_files: [
      {
        asset_path: '/fonts/naver/NanumNaMuJeongWeon.ttf',
        android_asset_path: 'fonts/NanumNaMuJeongWeon.ttf',
        original_file_name: '나눔손글씨 나무정원.ttf',
        format: 'truetype',
        weight: 400,
        style: 'normal',
      },
    ],
    css_font_family: '"NanumNaMuJeongWeon", "Nanum Pen Script", cursive',
  },
]

export const fontCatalogById = Object.fromEntries(fontCatalog.map((font) => [font.id, font]))

export const noteFontThemes = [
  {
    id: 'default-study',
    display_name: 'Lecture Hand',
    note_font_token: 'body.gang-bujangnim',
    heading_font_token: 'title.gang-inhan-wiro',
    memo_font_token: 'memo.namu-jeongwon',
  },
  {
    id: 'soft-journal',
    display_name: 'Soft Journal',
    note_font_token: 'body.neurit',
    heading_font_token: 'title.garam-yeonkkot',
    memo_font_token: 'memo.ddarege-eommaga',
  },
  {
    id: 'classroom-warmth',
    display_name: 'Classroom Warmth',
    note_font_token: 'body.goryeo',
    heading_font_token: 'title.galmaetgeul',
    memo_font_token: 'handwriting.nanum-pen',
  },
]

const blockTypeRecommendations = {
  heading: ['title.gang-inhan-wiro', 'title.garam-yeonkkot', 'title.galmaetgeul', 'handwriting.kkeuteumeori'],
  paragraph: ['body.gang-bujangnim', 'body.goryeo', 'body.neurit'],
  callout: ['memo.namu-jeongwon', 'memo.ddarege-eommaga', 'handwriting.dahaeng'],
  memo: ['memo.ddarege-eommaga', 'memo.namu-jeongwon', 'handwriting.gyuri-diary', 'handwriting.nanum-pen'],
  bullet: ['body.gang-bujangnim', 'body.goryeo', 'handwriting.nanum-pen'],
  toggle: ['body.goryeo', 'title.galmaetgeul', 'handwriting.nanum-pen'],
  image: ['memo.namu-jeongwon', 'handwriting.gyuri-diary', 'handwriting.sea'],
  audio: ['body.neurit', 'memo.ddarege-eommaga', 'handwriting.kkeuteumeori'],
  ink: ['handwriting.nanum-pen', 'handwriting.nanum-brush', 'handwriting.kkeuteumeori'],
  math: ['body.gang-bujangnim', 'body.goryeo', 'title.gang-inhan-wiro'],
  ai_summary: ['title.gang-inhan-wiro', 'memo.namu-jeongwon', 'body.neurit'],
}

export function getFont(fontToken) {
  return fontCatalogById[fontToken] ?? fontCatalogById['body.gang-bujangnim']
}

export function getRecommendedFonts(blockType) {
  const ids = blockTypeRecommendations[blockType] ?? blockTypeRecommendations.paragraph
  return ids.map((id) => fontCatalogById[id]).filter(Boolean)
}

export function getTheme(themeId) {
  return noteFontThemes.find((theme) => theme.id === themeId) ?? noteFontThemes[0]
}
