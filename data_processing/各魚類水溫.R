
# fishbase_params.R
# 從 FishBase 抓取台灣海釣圖鑑 47 種魚的參數，輸出 fishbase_params.json
#
# 使用方式：
#   1. 安裝 R（https://cran.r-project.org/）
#   2. 第一次使用先在 R 裡執行：
#        install.packages(c("rfishbase", "dplyr", "jsonlite", "tibble"))
#   3. 在這個檔案所在的資料夾執行：
#        Rscript fishbase_params.R
#      （或在 RStudio 開啟後按 Source）
#   4. 把產生的 fishbase_params.json 上傳回來
#
# 第一次執行會下載 FishBase 資料表，可能要等幾分鐘。

# ---- 0. 安裝套件（相容 R 4.3.x）----
# 最新版 dbplyr 需要較新的 dplyr（有 filter_out），R 4.3 拿不到，
# 所以這裡改裝舊版 dbplyr 2.5.0，再用 upgrade = "never" 安裝 rfishbase，
# 避免又被升級回新版。已經裝好的套件會直接略過。
# ※ 執行前請先 Session → Restart R，確保 dplyr 沒有被載入。

install.packages(c("rfishbase", "dplyr", "jsonlite", "tibble"))

repo <- "https://cloud.r-project.org"
for (p in c("remotes", "dplyr", "jsonlite", "tibble")) {
  if (!requireNamespace(p, quietly = TRUE)) install.packages(p, repos = repo)
}
if (!requireNamespace("rfishbase", quietly = TRUE)) {
  if (!requireNamespace("dbplyr", quietly = TRUE) ||
      !"filter_out" %in% getNamespaceExports("dplyr")) {
    remotes::install_version("dbplyr", version = "2.5.0",
                             repos = repo, upgrade = "never")
  }
  remotes::install_cran(c("duckdbfs", "rfishbase"),
                        repos = repo, upgrade = "never")
}

suppressPackageStartupMessages({
  library(rfishbase)
  library(dplyr)
  library(jsonlite)
  library(tibble)
})

fish <- tribble(
  ~id, ~common, ~name, ~sci,
  "abudefduf", "厚殼仔", "條紋豆娘魚", "Abudefduf vaigiensis",
  "tachiuo", "白帶", "日本帶魚", "Trichiurus japonicus",
  "umazura", "剝皮魚", "單角革單棘魨", "Aluterus monoceros",
  "kuromo", "黑毛", "瓜子鱲", "Girella punctata",
  "sawara", "馬加", "日本馬加鰆", "Scomberomorus niphonius",
  "saba", "花飛", "白腹鯖", "Scomber japonicus",
  "kanpachi", "紅甘", "杜氏鰤", "Seriola dumerili",
  "aigo", "茄苳仔", "褐臭肚魚", "Siganus fuscescens",
  "maruaji", "硬尾仔", "藍圓鰺", "Decapterus maruadsi",
  "nibe", "春子", "鱗鰭叫姑魚", "Johnius distinctus",
  "otolithes", "三牙", "紅牙鰔", "Otolithes ruber",
  "arius", "成仔", "斑海鯰", "Arius maculatus",
  "shigou", "石狗公", "石狗公", "Sebastiscus marmoratus",
  "ishidai", "石鯛", "條石鯛", "Oplegnathus fasciatus",
  "suzuki", "七星鱸", "日本花鱸", "Lateolabrax japonicus",
  "hedai", "黃錫鯛", "平鯛", "Rhabdosargus sarba",
  "shiroguchi", "白口", "白姑魚", "Pennahia argentata",
  "kibire", "黃鰭鯛", "黃鰭棘鯛", "Acanthopagrus latus",
  "kiguchi", "黃花魚", "大黃魚", "Larimichthys crocea",
  "kisu", "沙鮻", "多鱗沙鮻", "Sillago sihama",
  "tsubame", "午仔", "多鱗四指馬鮁", "Eleutheronema rhadinum",
  "taiwankurodai", "琉球黑鯛", "臺灣棘鯛", "Acanthopagrus taiwanensis",
  "takasago", "紅尾冬", "雙帶鱗鰭烏尾鮗", "Pterocaesio digramma",
  "kamasu", "竹梭", "斑條金梭魚", "Sphyraena jello",
  "sanyo", "蘇美", "三葉唇魚", "Cheilinus trilobatus",
  "isaki", "雞仔魚", "星雞魚", "Pomadasys kaakan",
  "taimai", "玳瑁", "玳瑁石斑魚", "Epinephelus quoyanus",
  "kotohiki", "花身仔", "花身鯻", "Terapon jarbua",
  "aigo2", "臭肚仔", "刺臭肚魚", "Siganus spinus",
  "kurodai", "烏格", "黑棘鯛", "Acanthopagrus schlegelii",
  "kinsen", "金鼓", "金錢魚", "Scatophagus argus",
  "gomafuedai", "紅槽", "銀紋笛鯛", "Lutjanus argentimaculatus",
  "aobudai", "青衣", "藍點鸚哥魚", "Scarus ghobban",
  "hiiragi", "金錢仔", "短棘鰏", "Leiognathus equulus",
  "ikekatsuo", "七星仔", "大口逆鉤鰺", "Scomberoides commersonnianus",
  "suma", "煙仔", "巴鰹", "Euthynnus affinis",
  "akame", "金目鱸", "尖吻鱸", "Lates calcarifer",
  "tachi2", "帶魚", "南海帶魚", "Trichiurus nanhaiensis",
  "kurodai3", "黑鯛", "太平洋棘鯛", "Acanthopagrus pacificus",
  "tamakai", "龍膽石斑", "鞍帶石斑魚", "Epinephelus lanceolatus",
  "nizadai", "倒吊", "杜氏刺尾鯛", "Acanthurus dussumieri",
  "datsu", "青旗", "鱷形叉尾鶴鱵", "Tylosurus crocodilus",
  "sugi", "海鱺", "海鱺", "Rachycentron canadum",
  "shiira", "鬼頭刀", "鬼頭刀", "Coryphaena hippurus",
  "gt", "牛港鰺", "浪人鰺", "Caranx ignobilis",
  "kosaba", "幽面仔", "斐氏鯧鰺", "Trachinotus baillonii",
  "hanaguro", "海雞母", "海雞母笛鯛", "Lutjanus rivulatus"
)

# ---- 1. 學名驗證：處理 FishBase 用的是同物異名的情況 ----
check_name <- function(s) {
  v <- tryCatch(suppressWarnings(validate_names(s)), error = function(e) NA_character_)
  v <- v[!is.na(v)]
  if (length(v) == 0) NA_character_ else v[1]
}
fish$sci_fishbase <- vapply(fish$sci, check_name, character(1))

missing <- fish %>% filter(is.na(sci_fishbase))
if (nrow(missing) > 0) {
  message("下列學名在 FishBase 找不到，輸出時參數會是 null：")
  print(missing %>% select(id, name, sci))
}
renamed <- fish %>% filter(!is.na(sci_fishbase), sci_fishbase != sci)
if (nrow(renamed) > 0) {
  message("下列學名在 FishBase 使用不同的有效名：")
  print(renamed %>% select(id, name, sci, sci_fishbase))
}

names_ok <- unique(na.omit(fish$sci_fishbase))

# ---- 2. species 表：最大體長、常見體長、深度 ----
sp <- species(names_ok) %>%
  select(any_of(c("SpecCode", "Species", "Length", "LTypeMaxM",
                  "CommonLength", "LTypeComM",
                  "DepthRangeShallow", "DepthRangeDeep")))

# ---- 3. estimate 表：偏好水溫、Bayesian 長度-體重 a、b ----
est <- estimate(names_ok) %>%
  select(any_of(c("Species", "MaxLengthTL",
                  "TempPrefMin", "TempPrefMean", "TempPrefMax",
                  "a", "b")))

if (!all(c("TempPrefMin", "TempPrefMax") %in% names(est))) {
  message("注意：這個版本的 estimate 表沒有 TempPref 欄位，目前有的欄位是：")
  print(names(estimate(names_ok[1])))
}

# ---- 4. 合併並輸出 ----
merged <- fish %>%
  left_join(sp,  by = c("sci_fishbase" = "Species")) %>%
  left_join(est, by = c("sci_fishbase" = "Species")) %>%
  distinct(id, .keep_all = TRUE)

# 某些欄位在不同版本可能不存在，缺的先補 NA
need <- c("SpecCode", "Length", "LTypeMaxM", "MaxLengthTL", "CommonLength",
          "DepthRangeShallow", "DepthRangeDeep",
          "TempPrefMin", "TempPrefMean", "TempPrefMax", "a", "b")
for (col in need) if (!col %in% names(merged)) merged[[col]] <- NA

out <- merged %>%
  transmute(
    id, common, name, sci, sci_fishbase,
    spec_code        = SpecCode,
    max_length_cm    = Length,
    max_length_type  = LTypeMaxM,
    max_length_tl_cm = MaxLengthTL,
    common_length_cm = CommonLength,
    depth_min_m      = DepthRangeShallow,
    depth_max_m      = DepthRangeDeep,
    temp_pref_min    = TempPrefMin,
    temp_pref_mean   = TempPrefMean,
    temp_pref_max    = TempPrefMax,
    lw_a             = a,
    lw_b             = b
  )

result <- list(
  source    = "FishBase via rfishbase",
  rfishbase = as.character(packageVersion("rfishbase")),
  retrieved = format(Sys.time(), "%Y-%m-%d %H:%M %Z"),
  notes     = "temp_pref_* 為 FishBase 依 AquaMaps 模型估計的偏好水溫；lw_a、lw_b 為 Bayesian length-weight（cm 全長、g）",
  fish      = out
)

write_json(result, "fishbase_params.json",
           pretty = TRUE, auto_unbox = TRUE, na = "null", digits = NA)

message(sprintf("完成：%d 種，其中偏好水溫有資料 %d 種、a/b 有資料 %d 種。",
                nrow(out),
                sum(!is.na(out$temp_pref_min)),
                sum(!is.na(out$lw_a))))
message("已輸出 fishbase_params.json")
