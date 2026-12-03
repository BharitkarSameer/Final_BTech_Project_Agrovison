import { useTranslation } from "react-i18next";
import { normalizeLang, type Lang } from "./i18n";
import { fieldLeafText } from "./fieldLeafText";

/** English guide lines, shown in Hindi or Marathi. The diagnosis keys stay English. */
const leafHi: Record<string, string> = {
  "Apple scab": "सेब की पपड़ी",
  "Black rot": "काला सड़न",
  "Cedar apple rust": "देवदार-सेब रतुआ",
  "Common rust": "सामान्य रतुआ",
  "Northern Leaf Blight": "उत्तरी पत्ती झुलसा",
  "Bacterial spot": "जीवाणु धब्बा",
  "Early blight": "अगेती झुलसा",
  "Late blight": "पछेती झुलसा",
  "Septoria leaf spot": "सेप्टोरिया पत्ती धब्बा",
  "Tomato Yellow Leaf Curl Virus": "टमाटर पीला पत्ती मोड़ विषाणु",
  Healthy: "स्वस्थ",
  Blast: "ब्लास्ट",
  "Brown Spot": "भूरा धब्बा",
  "Uncertain Condition (Low Confidence Diagnosis)": "अनिश्चित स्थिति (कम भरोसे का निदान)",

  "Concentric dark rings ('target spots') on older lower leaves.":
    "नीचे की पुरानी पत्तियों पर गोल गहरे छल्ले (निशाने जैसे धब्बे)।",
  "Yellow halo surrounding brown necrotic lesions.":
    "भूरे मरे हुए धब्बों के चारों ओर पीला घेरा।",
  "Stem collar rot in young seedlings and dark sunken lesions near fruit stems.":
    "नन्हे पौधों के तने के जोड़ पर सड़न, और फल के डंठल के पास गहरे धँसे धब्बे।",
  "Fungal pathogen *Alternaria solani*, thriving in warm temperatures (24-29°C) and high humidity or frequent overhead rain/irrigation.":
    "फफूँद *Alternaria solani*। यह 24–29°C गर्मी और अधिक नमी, या बार-बार ऊपर से होने वाली बारिश और सिंचाई में बढ़ती है।",
  "Use certified disease-free seeds and certified resistant cultivars.":
    "प्रमाणित, रोगमुक्त और रोगरोधी बीज या किस्म लगाएँ।",
  "Practice a 3-year crop rotation avoiding Solanaceous crops (potato, pepper, eggplant).":
    "तीन साल का फसल चक्र रखें। आलू, मिर्च और बैंगन एक के बाद एक न लगाएँ।",
  "Maintain wider plant spacing (60 x 45 cm) to facilitate air circulation and rapid canopy drying.":
    "पौधों के बीच 60 × 45 सेमी जगह रखें, ताकि हवा चले और पत्तियाँ जल्दी सूखें।",
  "Apply organic mulch around plant bases to prevent soil-splash of fungal spores onto foliage.":
    "पौधे की जड़ के चारों ओर जैविक मल्च बिछाएँ, ताकि मिट्टी के छींटों से फफूँद पत्तियों पर न पहुँचे।",
  "Prune and destroy infected lower leaves immediately at first onset; do not compost diseased leaves.":
    "पहला लक्षण दिखते ही नीचे की बीमार पत्तियाँ काटकर नष्ट करें। उन्हें खाद में न डालें।",
  "Avoid overhead irrigation; use drip irrigation to keep foliage dry.":
    "ऊपर से पानी न डालें। ड्रिप से पानी दें, ताकि पत्तियाँ सूखी रहें।",
  "Bio-control: Apply preventive bio-fungicides like *Trichoderma viride* or *Pseudomonas fluorescens* as soil drench / foliar spray.":
    "जैव नियंत्रण: *Trichoderma viride* या *Pseudomonas fluorescens* मिट्टी में या पत्तियों पर छिड़कें।",
  "Advisory: For severe outbreaks, consult your local Krishi Vigyan Kendra (KVK) or agricultural extension officer for recommended registered fungicides.":
    "सलाह: फैलाव तेज हो तो नज़दीकी कृषि विज्ञान केंद्र या कृषि अधिकारी से पंजीकृत दवा की सलाह लें।",

  "Irregular, water-soaked, pale green to brown lesions rapidly expanding on foliage.":
    "पत्तियों पर अनियमित, पानी से भीगे, हल्के हरे से भूरे धब्बे तेज़ी से फैलते हैं।",
  "White, cottony fungal growth on the undersides of leaves during humid conditions.":
    "नमी में पत्तियों की निचली सतह पर सफेद रुई जैसी फफूँद।",
  "Dark, firm, leathery brown rot on green or ripe tomato fruits.":
    "हरे या पके टमाटर पर गहरा, कड़ा, चमड़े जैसा भूरा सड़न।",
  "Oomycete pathogen *Phytophthora infestans*, spreading rapidly under cool (15-20°C), wet, foggy, or overcast weather.":
    "रोगकारक *Phytophthora infestans*। यह ठंडे (15–20°C), गीले, कोहरे या बादल वाले मौसम में तेज़ी से फैलता है।",
  "Destroy volunteer tomato and potato plants which serve as primary infection reservoirs.":
    "खेत में अपने-आप उगे टमाटर और आलू के पौधे नष्ट करें। उन्हीं से रोग फिर शुरू होता है।",
  "Select cultivars with demonstrated resistance to late blight.":
    "पछेती झुलसा सहने वाली जाँची हुई किस्में लगाएँ।",
  "Avoid planting near potato fields or in low-lying frost pockets with poor air drainage.":
    "आलू के खेत के पास, या नीची और हवा न रुकने वाली जगह पर न लगाएँ।",
  "Uproot and bury heavily infected plants to protect neighboring crops.":
    "बहुत बीमार पौधे उखाड़कर गाड़ दें, ताकि बगल की फसल बच जाए।",
  "Cease all sprinkler or overhead irrigation immediately.":
    "फव्वारा और ऊपर से पानी तुरंत बंद करें।",
  "Preventive biological control: Foliar spray of *Bacillus subtilis* formulations.":
    "जैविक बचाव: पत्तियों पर *Bacillus subtilis* का छिड़काव।",
  "Advisory: Late blight can destroy fields within days; report to your nearest agricultural university extension desk immediately for regional management alerts.":
    "सलाह: पछेती झुलसा कुछ दिनों में खेत साफ कर सकता है। तुरंत नज़दीकी कृषि विश्वविद्यालय के विस्तार केंद्र को बताएँ।",

  "Small (less than 3mm), dark brown to black, water-soaked circular spots on leaves.":
    "पत्तियों पर 3 मिमी से छोटे, गहरे भूरे से काले, पानी से भीगे गोल धब्बे।",
  "Leaf spots turn brown and dry with a slight greasy sheen; leaves may turn yellow and drop.":
    "धब्बे भूरे और सूखे हो जाते हैं, हल्की चिकनाहट रहती है। पत्तियाँ पीली होकर गिर सकती हैं।",
  "Small raised scab-like blisters on fruits with haloed margins.":
    "फलों पर छोटे उभरे छाले, किनारे पर हल्का घेरा।",
  "Bacterial complex (*Xanthomonas perforans* and related species), spread by seed contamination, wind-driven rain, and field worker tools.":
    "जीवाणु समूह (*Xanthomonas perforans* और मिलती-जुलती जातियाँ)। बीज, हवा वाली बारिश और औज़ारों से फैलता है।",
  "Use hot-water treated or certified pathogen-free seeds.":
    "गर्म पानी से उपचारित या प्रमाणित रोगमुक्त बीज लगाएँ।",
  "Sanitize trellising stakes, pruning shears, and nursery trays with disinfectant.":
    "खूँटियाँ, कैंची और नर्सरी की ट्रे कीटाणुनाशक से साफ करें।",
  "Never work in tomato fields when leaves are wet to prevent mechanical transmission.":
    "पत्तियाँ गीली हों तो टमाटर के खेत में काम न करें। छूने से रोग फैलता है।",
  "Remove severely spotted lower leaves during dry sunny afternoons.":
    "धूप वाली सूखी दोपहर में नीचे की बहुत धब्बेदार पत्तियाँ हटाएँ।",
  "Foliar spray of 5% Neem Seed Kernel Extract (NSKE) as an organic deterrent.":
    "पत्तियों पर 5% नीम बीज अर्क (NSKE) का छिड़काव करें।",
  "Advisory: Consult local agricultural extension specialists regarding registered copper-based bactericides and spray timings.":
    "सलाह: पंजीकृत ताँबा आधारित दवा और छिड़काव के समय के लिए स्थानीय कृषि विशेषज्ञ से पूछें।",

  "Marked upward curling and cup-shaped rolling of leaflet margins.":
    "पत्तियों के किनारे ऊपर की ओर मुड़कर कटोरी जैसे हो जाते हैं।",
  "Interveinal chlorosis (yellowing) with stunted, bunched terminal shoots ('bushy appearance').":
    "नसों के बीच पीलापन, और सिरे की डालियाँ छोटी व गुच्छेदार (झाड़ी जैसी)।",
  "Severe flower abortion and failure of fruit set.":
    "फूल झड़ जाते हैं और फल नहीं बनते।",
  "Begomovirus (*TYLCV*) transmitted exclusively by the Silverleaf Whitefly (*Bemisia tabaci*). Not seed-transmitted.":
    "विषाणु *TYLCV*। इसे केवल सफेद मक्खी (*Bemisia tabaci*) फैलाती है। बीज से नहीं फैलता।",
  "Install 40-50 mesh insect-proof netting in seedling nurseries.":
    "नर्सरी में 40–50 मेश की कीटरोधी जाली लगाएँ।",
  "Erect yellow sticky traps (15-20 traps/acre) to monitor and mass-trap whitefly vectors.":
    "पीले चिपचिपे जाल लगाएँ (15–20 प्रति एकड़), ताकि सफेद मक्खी दिखे और फँसे।",
  "Plant barrier crops like maize, sorghum, or pearl millet around tomato plots.":
    "टमाटर के प्लॉट के चारों ओर मक्का, ज्वार या बाजरा लगाएँ।",
  "Rogue out and destroy viral-infected plants within the first 30 days of transplanting.":
    "रोपाई के पहले 30 दिनों में विषाणु से ग्रस्त पौधे निकालकर नष्ट करें।",
  "Spray neem-based formulations (Azadirachtin 10,000 ppm) at 2-3 ml/L for whitefly nymph management.":
    "सफेद मक्खी के बच्चों के लिए नीम दवा (Azadirachtin 10,000 ppm) 2–3 मिली प्रति लीटर छिड़कें।",
  "Advisory: Consult your extension agronomist for IPM-compliant vector control strategies.":
    "सलाह: सफेद मक्खी के एकीकृत नियंत्रण के लिए विस्तार कृषि विशेषज्ञ से बात करें।",

  "Numerous small, circular lesions with dark brown margins and sunken grayish-white centers.":
    "कई छोटे गोल धब्बे, किनारा गहरा भूरा और बीच धँसा धूसर-सफेद।",
  "Tiny black fruiting bodies (pycnidia) visible inside lesion centers.":
    "धब्बे के बीच में छोटे काले फलन-पिंड (pycnidia) दिखते हैं।",
  "Progressive defoliation from bottom leaves upwards.":
    "नीचे की पत्तियों से ऊपर की ओर पत्तियाँ गिरती जाती हैं।",
  "Fungus *Septoria lycopersici*, overwintering in Solanaceous weed debris and splashing onto lower foliage.":
    "फफूँद *Septoria lycopersici*। यह आलू कुल के खरपतवार के अवशेष में रहती है और छींटों से नीचे की पत्तियों पर आती है।",
  "Practice deep summer plowing to bury crop residues.":
    "गर्मी में गहरी जुताई करें, ताकि फसल के अवशेष दब जाएँ।",
  "Stake and cage plants to elevate foliage off ground level.":
    "पौधों को सहारा और जाली दें, ताकि पत्तियाँ ज़मीन से ऊपर रहें।",
  "Maintain clean field borders free of nightshade family weeds.":
    "खेत की मेड़ आलू कुल के खरपतवार से साफ रखें।",
  "Prune infected leaves from ground up to 30 cm height.":
    "ज़मीन से 30 सेमी ऊँचाई तक की बीमार पत्तियाँ काटें।",
  "Bio-application of *Trichoderma harzianum* foliar wash.":
    "पत्तियों पर *Trichoderma harzianum* का जैव छिड़काव।",
  "Advisory: Seek advice from local crop protection personnel for appropriate fungicide rotation.":
    "सलाह: दवा बदल-बदलकर डालने के लिए स्थानीय फसल सुरक्षा अधिकारी से पूछें।",

  "Dark brown, angular spots with prominent concentric rings on older potato leaflets.":
    "आलू की पुरानी पत्तियों पर गहरे भूरे, कोणदार धब्बे और साफ गोल छल्ले।",
  "Affected leaves turn chlorotic, senesce prematurely, and cling to the plant stem.":
    "बीमार पत्तियाँ पीली होकर जल्दी सूखती हैं और तने से चिपकी रहती हैं।",
  "Sunken, irregular, dry dark rot on tuber skins.":
    "आलू के छिलके पर धँसा, अनियमित, सूखा गहरा सड़न।",
  "Fungus *Alternaria solani*, exacerbated by plant stress, nutrient deficiency, and wet/dry humidity cycles.":
    "फफूँद *Alternaria solani*। पौधे का तनाव, खाद की कमी, और बारी-बारी सूखा-गीला मौसम इसे बढ़ाता है।",
  "Use certified disease-free seed tubers.":
    "प्रमाणित रोगमुक्त बीज आलू लगाएँ।",
  "Ensure balanced fertilization; avoid nitrogen deficits during tuber bulking.":
    "संतुलित खाद दें। आलू बढ़ते समय नाइट्रोजन की कमी न होने दें।",
  "Maintain consistent soil moisture; avoid prolonged water deficit followed by heavy flood irrigation.":
    "नमी एक जैसी रखें। लंबे सूखे के बाद अचानक बहुत पानी न दें।",
  "De-haulm (remove vegetative tops) 10-14 days prior to harvest to prevent tuber skinning and spore contact.":
    "खुदाई से 10–14 दिन पहले ऊपर की बेल काट दें, ताकि आलू का छिलका और बीजाणु न मिलें।",
  "Bio-control: Seed tuber treatment with *Trichoderma viride* formulation (4-5 g/kg seed).":
    "जैव नियंत्रण: बीज आलू को *Trichoderma viride* से उपचारित करें (4–5 ग्राम प्रति किलो)।",
  "Advisory: Consult local KVK agronomists for recommended canopy protective sprays.":
    "सलाह: पत्तियों की सुरक्षा वाले छिड़काव के लिए स्थानीय कृषि विज्ञान केंद्र से पूछें।",

  "Water-soaked dark lesions appearing at leaf margins and leaf tips.":
    "पत्ती के किनारे और सिरे पर पानी से भीगे गहरे धब्बे।",
  "Rapid collapse of foliage during cold, moist weather (temperature 10-20°C, RH > 90%).":
    "ठंडे गीले मौसम (10–20°C, नमी 90% से अधिक) में पत्तियाँ अचानक मुरझा जाती हैं।",
  "Coppery-brown dry granular rot extending into the tuber flesh.":
    "ताँबे जैसा भूरा सूखा दानेदार सड़न आलू के गूदे तक जाता है।",
  "Oomycete *Phytophthora infestans*, primary threat to potato yields worldwide.":
    "*Phytophthora infestans*। दुनिया भर में आलू की पैदावार के लिए यह बड़ा खतरा है।",
  "Plant certified disease-free seed tubers from verified cool-climate seed zones.":
    "ठंडे प्रमाणित बीज क्षेत्र का रोगमुक्त बीज आलू लगाएँ।",
  "Plant resistant potato varieties recommended by ICAR-CPRI (Central Potato Research Institute).":
    "ICAR-CPRI (केंद्रीय आलू अनुसंधान संस्थान) की सुझाई रोगरोधी आलू किस्में लगाएँ।",
  "Proper earthing-up (hilling) to create a protective soil layer over developing tubers.":
    "आलू पर मिट्टी चढ़ाएँ, ताकि बढ़ते कंदों पर मिट्टी की परत रहे।",
  "Destroy cull piles and self-sown potato tubers before seasonal planting.":
    "मौसम की बुवाई से पहले फेंके आलू के ढेर और अपने-आप उगे आलू नष्ट करें।",
  "Prompt de-haulming when disease reaches threshold to safeguard underground tubers.":
    "रोग सीमा पर पहुँचे तो तुरंत ऊपर की बेल काटें, ताकि ज़मीन के अंदर का आलू बचे।",
  "Advisory: Immediately follow local ICAR-CPRI late blight forecasting service alerts.":
    "सलाह: ICAR-CPRI की पछेती झुलसा चेतावनी तुरंत मानें।",

  "Small, oval to elongate, powdery cinnamon-brown pustules (uredinia) on both upper and lower leaf surfaces.":
    "पत्ती के ऊपर और नीचे छोटे, अंडाकार से लंबे, दालचीनी जैसे भूरे चूर्णी फफोले।",
  "Pustules turn dark brownish-black late in the season as teliospores form.":
    "मौसम के अंत में ये फफोले गहरे भूरे-काले हो जाते हैं।",
  "Premature drying and chlorosis of heavily pustuled leaf tissue.":
    "बहुत फफोलों वाली पत्ती जल्दी सूखती और पीली होती है।",
  "Fungus *Puccinia sorghi*, favored by moderate temperatures (16-25°C) and high relative humidity.":
    "फफूँद *Puccinia sorghi*। 16–25°C और अधिक नमी में यह बढ़ती है।",
  "Plant resistant hybrids or composites certified for regional adaptability.":
    "अपने क्षेत्र के लिए प्रमाणित रोगरोधी संकर या कम्पोजिट लगाएँ।",
  "Early planting to allow crop maturity before peak airborne spore flights.":
    "जल्दी बोएँ, ताकि हवा से बीजाणुओं की भीड़ से पहले फसल पक जाए।",
  "Maintain optimal crop nutrition (balanced potash application helps plant resistance).":
    "संतुलित खाद रखें। संतुलित पोटाश पौधे की सहनशक्ति बढ़ाता है।",
  "Foliar spray with biological formulations or bio-stimulants upon first pustule detection.":
    "पहला फफोला दिखते ही पत्तियों पर जैविक दवा या बायो-स्टिमुलेंट छिड़कें।",
  "Advisory: Consult agricultural university extension experts for economic threshold evaluations.":
    "सलाह: छिड़काव आर्थिक रूप से कब ज़रूरी है, यह कृषि विश्वविद्यालय के विशेषज्ञ से पूछें।",

  "Long, elliptical, grayish-green or tan cigar-shaped lesions (3-15 cm long).":
    "लंबे, अंडाकार, धूसर-हरे या भूरे सिगार जैसे धब्बे (3–15 सेमी)।",
  "Lesions develop dark olive-colored fungal sporulation during damp mornings.":
    "गीली सुबह इन धब्बों पर गहरे जैतूनी रंग की फफूँद उगती है।",
  "Entire leaves wither and die, giving the canopy a burnt or blighted appearance.":
    "पूरी पत्तियाँ सूखकर मर जाती हैं और खेत जला हुआ सा दिखता है।",
  "Fungus *Exserohilum turcicum*, surviving in corn residue and spreading via wind and rain-splash in humid weather.":
    "फफूँद *Exserohilum turcicum*। यह मक्के के अवशेष में रहती है और नमी में हवा व बारिश के छींटों से फैलती है।",
  "Incorporate crop residues by deep tillage after harvest.":
    "कटाई के बाद गहरी जुताई से अवशेष मिट्टी में मिला दें।",
  "Rotate corn with non-grass crops (soybean, legumes, cowpea).":
    "मक्के के बाद घास कुल की जगह सोयाबीन, दलहन या लोबिया लगाएँ।",
  "Select resistant cultivars recommended by Indian Institute of Maize Research (ICAR-IIMR).":
    "भारतीय मक्का अनुसंधान संस्थान (ICAR-IIMR) की सुझाई रोगरोधी किस्में लगाएँ।",
  "Monitor fields regularly around flowering (tasseling/silking stage).":
    "फूल आने (नर मंजरी और रेशम) के आसपास खेत नियमित देखें।",
  "Bio-fungicide spray: *Pseudomonas fluorescens* (0.2%) at first sign of lower leaf lesions.":
    "जैव फफूँदनाशक: नीचे की पत्तियों पर पहला धब्बा दिखते ही *Pseudomonas fluorescens* (0.2%) छिड़कें।",
  "Advisory: Contact your local agricultural extension service if lesions appear on the ear leaf before silking.":
    "सलाह: रेशम आने से पहले भुट्टे वाली पत्ती पर धब्बा दिखे तो स्थानीय कृषि विस्तार सेवा को बताएँ।",

  "Small, water-soaked, blistering spots on leaves that turn dark brown with pale centers.":
    "पत्तियों पर छोटे, पानी से भीगे छाले, जो गहरे भूरे हो जाते हैं और बीच हल्का रहता है।",
  "Substantial defoliation exposing bell peppers to sunscald.":
    "बहुत पत्तियाँ गिरने से शिमला मिर्च धूप से झुलस जाती है।",
  "Rough, raised, warty scabs on fruit surfaces.":
    "फल की सतह पर खुरदरे, उभरे, मस्से जैसे दाग।",
  "Bacterium *Xanthomonas euvesicatoria*, favored by warm, humid, rainy weather.":
    "जीवाणु *Xanthomonas euvesicatoria*। गर्म, नम और बरसाती मौसम में बढ़ता है।",
  "Sow certified pathogen-free pepper seed.":
    "प्रमाणित रोगमुक्त मिर्च का बीज बोएँ।",
  "Do not sprinkle water onto pepper foliage; use furrow or drip systems.":
    "मिर्च की पत्तियों पर फव्वारा न डालें। नाली या ड्रिप से पानी दें।",
  "Rotate out of Solanaceae crops for minimum two seasons.":
    "कम से कम दो मौसम आलू कुल की फसल न लगाएँ।",
  "Sanitize implements between plant rows.":
    "कतार बदलते समय औज़ार साफ करें।",
  "Foliar application of bio-agent *Bacillus pumilus* or copper-mancozeb tank mixes according to extension advisory.":
    "सलाह के अनुसार पत्तियों पर *Bacillus pumilus* या कॉपर-मैंकोज़ेब का छिड़काव।",
  "Advisory: Seek guidance from your horticultural extension officer for approved regional bactericides.":
    "सलाह: अपने क्षेत्र की मंज़ूर जीवाणु दवा के लिए बागवानी अधिकारी से पूछें।",

  "Olive-green, velvety circular spots on leaves with fuzzy or feathered margins.":
    "पत्तियों पर जैतूनी हरे, मखमली गोल धब्बे, किनारा धुँधला।",
  "Lesions darken, become metallic olive-black, and puckered/distorted.":
    "धब्बे गहरे, चमकदार जैतूनी-काले हो जाते हैं और पत्ती सिकुड़ती है।",
  "Dark, corky scabs on apple skin causing cracked, deformed fruit.":
    "सेब के छिलके पर गहरे कॉर्क जैसे दाग, फल फटता और बिगड़ता है।",
  "Fungus *Venturia inaequalis*, overwintering in fallen leaves on orchard floors.":
    "फफूँद *Venturia inaequalis*। यह बाग की गिरी पत्तियों में सर्दियाँ बिताती है।",
  "Prune tree canopy annually to permit sunlight penetration and rapid leaf drying.":
    "हर साल छत्र काटें, ताकि धूप पहुँचे और पत्तियाँ जल्दी सूखें।",
  "Shred or rake and compost fallen autumn orchard leaves with urea solution to accelerate decomposition.":
    "पतझड़ की गिरी पत्तियाँ समेटकर यूरिया घोल के साथ खाद बनाएँ, ताकि वे जल्दी सड़ें।",
  "Plant scab-resistant apple cultivars.":
    "पपड़ीरोधी सेब की किस्में लगाएँ।",
  "Orchard floor sanitation is critical to eliminate overwintering ascospore sources.":
    "बाग की ज़मीन साफ रखना ज़रूरी है, ताकि सर्दियों में बचे बीजाणु खत्म हों।",
  "Bio-fungicide applications of *Serenade* (*Bacillus subtilis*) or horticultural oils during bud break.":
    "कली फूटते समय *Serenade* (*Bacillus subtilis*) या बागवानी तेल लगाएँ।",
  "Advisory: Follow local horticulture university apple spray schedules for green tip and petal fall stages.":
    "सलाह: हरी नोक और पंखुड़ी गिरने की अवस्था के लिए स्थानीय बागवानी विश्वविद्यालय का छिड़काव कार्यक्रम मानें।",

  "Frogeye leaf spots: circular lesions with light brown centers and distinct dark purple margins.":
    "मेंढक-आँख जैसे धब्बे: बीच हल्का भूरा, किनारा साफ गहरा बैंगनी।",
  "Firm, dry rot on fruits with alternating light and dark concentric brown bands.":
    "फल पर कड़ा सूखा सड़न, हल्के और गहरे भूरे गोल छल्ले बारी-बारी।",
  "Sunken reddish-brown cankers on branches and tree trunks.":
    "डालियों और तने पर धँसे लाल-भूरे कैंकर।",
  "Fungus *Botryosphaeria obtusa*, infecting through bark wounds, fire blight cankers, and mechanical cuts.":
    "फफूँद *Botryosphaeria obtusa*। छाल के घाव, फायर ब्लाइट के कैंकर और कटाई के घाव से घुसती है।",
  "Prune out dead wood, fire blight strikes, and mummified fruits during winter dormancy.":
    "सर्दियों की सुप्तावस्था में सूखी लकड़ी, फायर ब्लाइट की डालियाँ और सूखे फल काटें।",
  "Remove all prunings from the orchard; burn or deep bury them.":
    "कटी टहनियाँ बाग से हटाएँ। जलाएँ या गहरा गाड़ें।",
  "Avoid damaging tree bark with pruning shears or machinery.":
    "कैंची या मशीन से पेड़ की छाल न छीले।",
  "Sanitize pruning cuts with an approved horticultural tree wound sealant.":
    "कटाव पर मंज़ूर बागवानी घाव-सील लगाएँ।",
  "Maintain tree vigor through balanced soil testing and irrigation.":
    "मिट्टी जाँच और संतुलित पानी से पेड़ मज़बूत रखें।",
  "Advisory: Consult regional pomology extension officers for dormant spray recommendations.":
    "सलाह: सुप्त अवस्था के छिड़काव के लिए क्षेत्रीय फल-विज्ञान अधिकारी से पूछें।",

  "Bright yellow-orange or reddish circular spots on upper leaf surfaces.":
    "पत्ती की ऊपरी सतह पर चमकीले पीले-नारंगी या लाल गोल धब्बे।",
  "Cluster cups (aecia) producing tube-like projections on the underside of leaf spots.":
    "धब्बों के नीचे नली जैसे उभार (aecia)।",
  "Fruit distortion with orange-yellow ring lesions.":
    "फल का आकार बिगड़ना और नारंगी-पीले छल्लेदार धब्बे।",
  "Heteroecious rust fungus *Gymnosporangium juniperi-virginianae*, requiring both apple and Eastern red cedar/juniper trees to complete its life cycle.":
    "रतुआ फफूँद *Gymnosporangium juniperi-virginianae*। इसका जीवनचक्र पूरा होने के लिए सेब और लाल देवदार या जुनिपर दोनों पेड़ चाहिए।",
  "Remove cedar/juniper trees within a 500-meter radius of the apple orchard where practical.":
    "जहाँ संभव हो, सेब के बाग के 500 मीटर के अंदर देवदार या जुनिपर के पेड़ हटाएँ।",
  "Prune out rust galls ('cedar apples') on nearby junipers before spring rains.":
    "बसंत की बारिश से पहले पास के जुनिपर पर रतुआ की गाँठें ('cedar apples') काट दें।",
  "Select rust-resistant apple cultivars.":
    "रतुआरोधी सेब की किस्में चुनें।",
  "Inspect junipers in early spring for brown galls with orange gelatinous horns.":
    "बसंत की शुरुआत में जुनिपर पर भूरी गाँठें और नारंगी जेली जैसे सींग देखें।",
  "Apply sulfur-based or bio-fungicide protective foliar cover during pink bud to petal fall.":
    "गुलाबी कली से पंखुड़ी गिरने तक गंधक या जैव फफूँदनाशक की सुरक्षा परत पत्तियों पर लगाएँ।",
  "Advisory: Contact your regional horticulture advisory desk for gall emergence alerts.":
    "सलाह: गाँठें निकलने की चेतावनी के लिए क्षेत्रीय बागवानी सलाह केंद्र से संपर्क करें।",

  "Spindle-shaped (eye-shaped) lesions with gray/whitish centers and brown or reddish-brown borders on leaves.":
    "पत्तियों पर आँख जैसे धब्बे, बीच धूसर या सफेद और किनारा भूरा या लाल-भूरा।",
  "Neck blast: dark necrotic lesions at the panicle neck causing 'empty heads' (white heads).":
    "गर्दन ब्लास्ट: बाली की गर्दन पर गहरे मरे धब्बे, जिससे खाली सफेद बालियाँ बनती हैं।",
  "Node blast: nodal rotting causing culms to lodge.":
    "गाँठ ब्लास्ट: गाँठ सड़ने से तना गिर जाता है।",
  "Fungus *Magnaporthe oryzae* (*Pyricularia oryzae*), devastating in low night temperatures (18-20°C) with high relative humidity (>90%) and excessive nitrogen fertilization.":
    "फफूँद *Magnaporthe oryzae* (*Pyricularia oryzae*)। रात का तापमान 18–20°C, नमी 90% से अधिक और बहुत नाइट्रोजन होने पर यह बहुत नुकसान करती है।",
  "Use blast-resistant varieties recommended by ICAR-NRRI (National Rice Research Institute).":
    "ICAR-NRRI (राष्ट्रीय चावल अनुसंधान संस्थान) की सुझाई ब्लास्टरोधी किस्में लगाएँ।",
  "Avoid excessive or split-less nitrogen applications; follow Soil Health Card recommendations.":
    "बहुत या एक बार में सारा नाइट्रोजन न दें। मृदा स्वास्थ्य कार्ड मानें।",
  "Maintain adequate water depth in paddy fields; avoid severe water stress.":
    "धान के खेत में पर्याप्त पानी रखें। कड़ा सूखा न पड़ने दें।",
  "Treat seed with *Pseudomonas fluorescens* (10 g/kg seed) before sowing.":
    "बुवाई से पहले बीज को *Pseudomonas fluorescens* से उपचारित करें (10 ग्राम प्रति किलो)।",
  "Foliar spray with *P. fluorescens* (0.2%) at booting and heading stages.":
    "गाभा और बाली निकलते समय *P. fluorescens* (0.2%) पत्तियों पर छिड़कें।",
  "Advisory: Consult local state agriculture department officers or KVK for registered blast bio-control and IPM protocols.":
    "सलाह: पंजीकृत ब्लास्ट जैव नियंत्रण और आईपीएम के लिए राज्य कृषि विभाग या कृषि विज्ञान केंद्र से पूछें।",

  "Small, oval to circular, sesame seed-shaped brown spots evenly distributed on leaf blades.":
    "पत्ती पर छोटे, तिल जैसे भूरे धब्बे, पूरे पत्ते पर बराबर फैले।",
  "Mature lesions develop light brown to gray centers with dark brown borders.":
    "पुराने धब्बों का बीच हल्का भूरा या धूसर और किनारा गहरा भूरा होता है।",
  "Black discoloration and shriveled grains on affected panicles.":
    "प्रभावित बालियों पर दाने काले और सिकुड़े होते हैं।",
  "Fungus *Bipolaris oryzae*, strongly correlated with nutrient-depleted, sandy, or potash-deficient soils ('poor man's disease').":
    "फफूँद *Bipolaris oryzae*। कमज़ोर, रेतीली या पोटाश की कमी वाली मिट्टी से यह जुड़ा है।",
  "Soil testing and correction of micronutrient deficiencies (especially potassium, zinc, and silicon).":
    "मिट्टी जाँचकर सूक्ष्म पोषक, खासकर पोटाश, जस्ता और सिलिकॉन, पूरे करें।",
  "Use certified disease-free seeds; practice hot water seed treatment (52-54°C for 10-12 minutes).":
    "प्रमाणित रोगमुक्त बीज लगाएँ। गर्म पानी से बीज उपचार करें (52–54°C पर 10–12 मिनट)।",
  "Green manuring with *Sesbania* (Dhaincha) to enhance soil organic matter.":
    "मिट्टी का जैविक पदार्थ बढ़ाने के लिए ढैंचा (*Sesbania*) की हरी खाद दें।",
  "Apply potash in split doses along with recommended balanced NPK.":
    "सुझाई संतुलित एनपीके के साथ पोटाश किस्तों में दें।",
  "Seed treatment with *Trichoderma viride* (4 g/kg seed).":
    "बीज को *Trichoderma viride* से उपचारित करें (4 ग्राम प्रति किलो)।",
  "Advisory: Contact your local agricultural extension service for soil amendment and micronutrient recommendations.":
    "सलाह: मिट्टी सुधार और सूक्ष्म पोषक के लिए स्थानीय कृषि विस्तार सेवा से संपर्क करें।",

  "Leaf exhibits vibrant, uniform green coloration without necrotic lesions.":
    "पत्ती एक समान चमकीली हरी है, मरे हुए धब्बे नहीं हैं।",
  "Healthy venation and normal leaf morphology.":
    "नसें स्वस्थ हैं और पत्ती का आकार सामान्य है।",
  "Absence of fungal pustules, chlorotic halos, or viral mosaic mottling.":
    "फफूँद के फफोले, पीले घेरे या विषाणु के चितकबरे धब्बे नहीं हैं।",
  "Plant exhibits normal physiological development and vigorous canopy growth.":
    "पौधा सामान्य रूप से बढ़ रहा है और पत्तियाँ घनी हैं।",
  "Continue balanced crop nutrition based on soil test recommendations.":
    "मिट्टी जाँच के अनुसार संतुलित खाद जारी रखें।",
  "Maintain optimal irrigation schedules to prevent drought or waterlogging stress.":
    "पानी ऐसा दें कि न सूखा पड़े और न खेत भर जाए।",
  "Conduct routine weekly field scouting to catch early pest or pathogen arrivals.":
    "हर हफ्ते खेत देखें, ताकि कीट या रोग शुरुआत में पकड़ में आएँ।",
  "Keep field perimeter free of volunteer weeds that act as alternate hosts.":
    "मेड़ उन खरपतवारों से साफ रखें जो रोग को पनाह देते हैं।",
  "Ensure proper crop canopy spacing and light penetration.":
    "पौधों के बीच जगह रखें, ताकि रोशनी अंदर पहुँचे।",
  "Maintain good soil drainage and healthy root respiration.":
    "पानी निकासी अच्छी रखें, ताकि जड़ें साँस ले सकें।",
  "Preserve beneficial insects (predatory mites, ladybird beetles, lacewings).":
    "लाभकारी कीट बचाएँ: शिकारी माइट, लेडीबर्ड और लेसविंग।",
  "No immediate chemical or curative intervention required.":
    "अभी किसी दवा की ज़रूरत नहीं।",
  "Continue monitoring field every 5 to 7 days.":
    "हर 5 से 7 दिन खेत देखते रहें।",
  "Log this scan in your history to maintain seasonal health tracking records.":
    "मौसम का हिसाब रखने के लिए यह जाँच इतिहास में रखें।",

  "Visual features could not be matched with high confidence to known disease patterns.":
    "दिखे लक्षण किसी ज्ञात रोग से पूरे भरोसे के साथ नहीं मिले।",
  "Image may have irregular lighting, shadow obscuration, or atypical background elements.":
    "फोटो में रोशनी असमान हो सकती है, छाया पड़ सकती है, या पीछे की चीज़ें अलग हो सकती हैं।",
  "Symptoms may represent non-pathogenic abiotic stress (sunscald, nutrient imbalance, wind burn).":
    "यह रोग न होकर धूप से झुलसना, खाद का असंतुलन या हवा से जलना भी हो सकता है।",
  "Low model confidence (< 60%) or unfamiliar crop/symptom pattern.":
    "मॉडल का भरोसा 60% से कम है, या यह फसल या लक्षण उसे पता नहीं।",
  "Take another scan in bright, indirect, natural daytime lighting.":
    "दिन की तेज, सीधी न पड़ने वाली रोशनी में एक और फोटो लें।",
  "Position the device 15-25 cm from a single symptomatic leaf against a clean neutral background.":
    "एक बीमार पत्ती से 15–25 सेमी दूर, साफ सादे बैकग्राउंड पर फोन रखें।",
  "Check whether the crop species is supported in the system catalog.":
    "देखें कि यह फसल सिस्टम की सूची में है या नहीं।",
  "Avoid applying broad-spectrum pesticides without confirmed diagnostic identification.":
    "रोग पक्का हुए बिना चौड़े असर वाली दवा न डालें।",
  "Examine both upper and lower leaf surfaces for microscopic pests or mite webs.":
    "पत्ती के ऊपर और नीचे छोटे कीट या माइट का जाला देखें।",
  "Collect 2-3 fresh leaf samples in a clean paper bag for expert in-person evaluation.":
    "विशेषज्ञ को दिखाने के लिए 2–3 ताज़ी पत्तियाँ साफ कागज़ की थैली में रखें।",
  "Retake scan with closer focus on the affected leaf area.":
    "बीमार हिस्से पर पास से फोकस करके फोटो फिर लें।",
  "Consult your nearest Krishi Vigyan Kendra (KVK) or district agricultural extension desk for certified lab diagnosis.":
    "पक्की प्रयोगशाला जाँच के लिए नज़दीकी कृषि विज्ञान केंद्र या ज़िला कृषि विस्तार डेस्क से मिलें।",

  "Isolate or prune visibly infected lower foliage to reduce inoculum spread.":
    "दिख रही बीमार नीचे की पत्तियाँ अलग करें या काटें, ताकि रोग कम फैले।",
  "Avoid overhead sprinkler irrigation; keep the canopy dry.":
    "ऊपर से फव्वारा न चलाएँ। पत्तियाँ सूखी रखें।",
  "Consult local extension officer / Krishi Vigyan Kendra for approved bio-control formulations.":
    "मंज़ूर जैव नियंत्रण दवा के लिए स्थानीय कृषि अधिकारी या कृषि विज्ञान केंद्र से पूछें।",

  "Visible symptomatic changes affecting foliar photosynthetic efficiency.":
    "पत्तियों में ऐसे बदलाव दिख रहे हैं जो उनकी भोजन बनाने की क्षमता घटाते हैं।",
  "Use certified disease-resistant seeds and clean planting materials.":
    "प्रमाणित रोगरोधी बीज और साफ रोपण सामग्री लगाएँ।",
  "Implement multi-season crop rotation away from the host plant family.":
    "कई मौसम तक उसी कुल की फसल न लगाएँ।",
  "Maintain optimal spacing for good canopy airflow and sanitation.":
    "हवा और सफाई के लिए पौधों के बीच सही दूरी रखें।",
  "Prune infected plant portions with sterilized shears; avoid spreading debris.":
    "बीमार हिस्से साफ की हुई कैंची से काटें। कचरा इधर-उधर न फैलाएँ।",
  "Avoid handling plants during wet mornings to prevent bacterial/fungal transfer.":
    "गीली सुबह पौधे न छुएँ, ताकि जीवाणु या फफूँद न फैले।",
  "Apply registered bio-protectants (e.g., Trichoderma or Neem-based extracts) as preventive drench.":
    "बचाव के लिए पंजीकृत जैव रक्षक (जैसे ट्राइकोडर्मा या नीम अर्क) मिट्टी में दें।",
  "Consult your local agricultural extension service or university helpline with sample photos for localized chemical or biological treatment advisory.":
    "स्थानीय दवा या जैविक उपचार के लिए नमूना फोटो के साथ कृषि विस्तार सेवा या विश्वविद्यालय हेल्पलाइन से पूछें।",
};

const leafMr: Record<string, string> = {
  "Apple scab": "सफरचंद खरुज",
  "Black rot": "काळा कुज",
  "Cedar apple rust": "देवदार सफरचंद गंज",
  "Common rust": "सामान्य गंज",
  "Northern Leaf Blight": "उत्तर पान करपा",
  "Bacterial spot": "जिवाणू ठिपका",
  "Early blight": "लवकर येणारा करपा",
  "Late blight": "उशिरा येणारा करपा",
  "Septoria leaf spot": "सेप्टोरिया पान ठिपका",
  "Tomato Yellow Leaf Curl Virus": "टोमॅटो पिवळा पान मुरगळ विषाणू",
  Healthy: "निरोगी",
  Blast: "ब्लास्ट",
  "Brown Spot": "तपकिरी ठिपका",
  "Uncertain Condition (Low Confidence Diagnosis)": "अनिश्चित स्थिती (कमी विश्वासाचे निदान)",

  "Concentric dark rings ('target spots') on older lower leaves.":
    "खालच्या जुन्या पानांवर गोल काळे कडे (नेम सारखे ठिपके).",
  "Yellow halo surrounding brown necrotic lesions.":
    "तपकिरी मेलेल्या ठिपक्यांभोवती पिवळा वर्तुळ.",
  "Stem collar rot in young seedlings and dark sunken lesions near fruit stems.":
    "लहान रोपांच्या खोडाच्या जोडावर कुज, आणि फळाच्या देठाजवळ गडद खोल ठिपके.",
  "Fungal pathogen *Alternaria solani*, thriving in warm temperatures (24-29°C) and high humidity or frequent overhead rain/irrigation.":
    "बुरशी *Alternaria solani*. 24–29°C उष्णता आणि जास्त ओलावा, किंवा वरून वारंवार पाऊस व पाणी दिल्यास ही वाढते.",
  "Use certified disease-free seeds and certified resistant cultivars.":
    "प्रमाणित, रोगमुक्त आणि रोगप्रतिरोधक बियाणे किंवा जात लावा.",
  "Practice a 3-year crop rotation avoiding Solanaceous crops (potato, pepper, eggplant).":
    "तीन वर्षांचे पीक फेरपालट ठेवा. बटाटा, मिरची आणि वांगी एकामागोमाग लावू नका.",
  "Maintain wider plant spacing (60 x 45 cm) to facilitate air circulation and rapid canopy drying.":
    "रोपांमध्ये 60 × 45 सेमी अंतर ठेवा, म्हणजे हवा खेळेल आणि पाने लवकर सुकतील.",
  "Apply organic mulch around plant bases to prevent soil-splash of fungal spores onto foliage.":
    "रोपाच्या बुंध्याभोवती सेंद्रिय आच्छादन द्या, म्हणजे मातीच्या शिडकाव्यातून बुरशी पानांवर जाणार नाही.",
  "Prune and destroy infected lower leaves immediately at first onset; do not compost diseased leaves.":
    "पहिले लक्षण दिसताच खालची आजारी पाने कापून नष्ट करा. त्या खतात टाकू नका.",
  "Avoid overhead irrigation; use drip irrigation to keep foliage dry.":
    "वरून पाणी देऊ नका. ठिबकने पाणी द्या, म्हणजे पाने कोरडी राहतील.",
  "Bio-control: Apply preventive bio-fungicides like *Trichoderma viride* or *Pseudomonas fluorescens* as soil drench / foliar spray.":
    "जैव नियंत्रण: *Trichoderma viride* किंवा *Pseudomonas fluorescens* जमिनीत किंवा पानांवर फवारा.",
  "Advisory: For severe outbreaks, consult your local Krishi Vigyan Kendra (KVK) or agricultural extension officer for recommended registered fungicides.":
    "सल्ला: प्रसार वाढला तर जवळच्या कृषी विज्ञान केंद्राकडून नोंदणीकृत औषधाचा सल्ला घ्या.",

  "Irregular, water-soaked, pale green to brown lesions rapidly expanding on foliage.":
    "पानांवर अनियमित, पाण्याने भिजलेले, फिकट हिरवे ते तपकिरी ठिपके वेगाने पसरतात.",
  "White, cottony fungal growth on the undersides of leaves during humid conditions.":
    "ओलाव्याने पानांच्या खालच्या बाजूला पांढरी कापसासारखी बुरशी.",
  "Dark, firm, leathery brown rot on green or ripe tomato fruits.":
    "हिरव्या किंवा पिकलेल्या टोमॅटोवर गडद, टणक, चामड्यासारखा तपकिरी कुज.",
  "Oomycete pathogen *Phytophthora infestans*, spreading rapidly under cool (15-20°C), wet, foggy, or overcast weather.":
    "रोगकारक *Phytophthora infestans*. थंड (15–20°C), ओलसर, धुके किंवा ढगाळ हवामानात हा वेगाने पसरतो.",
  "Destroy volunteer tomato and potato plants which serve as primary infection reservoirs.":
    "शेतात आपोआप उगवलेली टोमॅटो आणि बटाट्याची रोपे नष्ट करा. तिथून रोग पुन्हा सुरू होतो.",
  "Select cultivars with demonstrated resistance to late blight.":
    "उशिरा येणारा करपा सहन करणाऱ्या तपासलेल्या जाती लावा.",
  "Avoid planting near potato fields or in low-lying frost pockets with poor air drainage.":
    "बटाट्याच्या शेताजवळ, किंवा सखल आणि हवा अडकणाऱ्या जागी लावू नका.",
  "Uproot and bury heavily infected plants to protect neighboring crops.":
    "खूप आजारी रोपे उपटून पुरा, म्हणजे शेजारचे पीक वाचेल.",
  "Cease all sprinkler or overhead irrigation immediately.":
    "तुषार आणि वरून पाणी ताबडतोब बंद करा.",
  "Preventive biological control: Foliar spray of *Bacillus subtilis* formulations.":
    "जैविक बचाव: पानांवर *Bacillus subtilis* ची फवारणी.",
  "Advisory: Late blight can destroy fields within days; report to your nearest agricultural university extension desk immediately for regional management alerts.":
    "सल्ला: उशिरा येणारा करपा काही दिवसांत शेत साफ करू शकतो. ताबडतोब जवळच्या कृषी विद्यापीठाच्या विस्तार कक्षात कळवा.",

  "Small (less than 3mm), dark brown to black, water-soaked circular spots on leaves.":
    "पानांवर 3 मिमीपेक्षा लहान, गडद तपकिरी ते काळे, पाण्याने भिजलेले गोल ठिपके.",
  "Leaf spots turn brown and dry with a slight greasy sheen; leaves may turn yellow and drop.":
    "ठिपके तपकिरी आणि कोरडे होतात, हलकी तेलकट चमक राहते. पाने पिवळी होऊन गळू शकतात.",
  "Small raised scab-like blisters on fruits with haloed margins.":
    "फळांवर लहान उंच फोड, कडेला हलके वर्तुळ.",
  "Bacterial complex (*Xanthomonas perforans* and related species), spread by seed contamination, wind-driven rain, and field worker tools.":
    "जिवाणू समूह (*Xanthomonas perforans* आणि जवळच्या जाती). बियाणे, वाऱ्यासह पाऊस आणि अवजारांतून पसरतो.",
  "Use hot-water treated or certified pathogen-free seeds.":
    "गरम पाण्याने उपचारित किंवा प्रमाणित रोगमुक्त बियाणे लावा.",
  "Sanitize trellising stakes, pruning shears, and nursery trays with disinfectant.":
    "काठ्या, कात्री आणि रोपवाटिकेच्या ट्रे जंतुनाशकाने स्वच्छ करा.",
  "Never work in tomato fields when leaves are wet to prevent mechanical transmission.":
    "पाने ओली असताना टोमॅटोच्या शेतात काम करू नका. स्पर्शाने रोग पसरतो.",
  "Remove severely spotted lower leaves during dry sunny afternoons.":
    "कोरड्या ऊन असलेल्या दुपारी खालची खूप ठिपके असलेली पाने काढा.",
  "Foliar spray of 5% Neem Seed Kernel Extract (NSKE) as an organic deterrent.":
    "पानांवर 5% निंबोळी अर्क (NSKE) फवारा.",
  "Advisory: Consult local agricultural extension specialists regarding registered copper-based bactericides and spray timings.":
    "सल्ला: नोंदणीकृत तांबे औषध आणि फवारणीच्या वेळेसाठी स्थानिक कृषी तज्ञाकडे विचारा.",

  "Marked upward curling and cup-shaped rolling of leaflet margins.":
    "पानांच्या कडा वर वळून वाटीसारख्या होतात.",
  "Interveinal chlorosis (yellowing) with stunted, bunched terminal shoots ('bushy appearance').":
    "शिरांच्या मधे पिवळेपणा, आणि शेंड्याच्या फांद्या आखूड व गुच्छासारख्या (झुडपासारख्या).",
  "Severe flower abortion and failure of fruit set.":
    "फुले गळतात आणि फळे धरत नाहीत.",
  "Begomovirus (*TYLCV*) transmitted exclusively by the Silverleaf Whitefly (*Bemisia tabaci*). Not seed-transmitted.":
    "विषाणू *TYLCV*. हा फक्त पांढरी माशी (*Bemisia tabaci*) पसरवते. बियाण्यातून जात नाही.",
  "Install 40-50 mesh insect-proof netting in seedling nurseries.":
    "रोपवाटिकेत 40–50 मेशची कीटकरोधक जाळी लावा.",
  "Erect yellow sticky traps (15-20 traps/acre) to monitor and mass-trap whitefly vectors.":
    "पिवळे चिकट सापळे लावा (एकरी 15–20), म्हणजे पांढरी माशी दिसेल आणि अडकेल.",
  "Plant barrier crops like maize, sorghum, or pearl millet around tomato plots.":
    "टोमॅटोच्या प्लॉटभोवती मका, ज्वारी किंवा बाजरी लावा.",
  "Rogue out and destroy viral-infected plants within the first 30 days of transplanting.":
    "लागवडीनंतर पहिल्या 30 दिवसांत विषाणूग्रस्त रोपे काढून नष्ट करा.",
  "Spray neem-based formulations (Azadirachtin 10,000 ppm) at 2-3 ml/L for whitefly nymph management.":
    "पांढऱ्या माशीच्या पिलांसाठी निंबाचे औषध (Azadirachtin 10,000 ppm) 2–3 मिली प्रति लिटर फवारा.",
  "Advisory: Consult your extension agronomist for IPM-compliant vector control strategies.":
    "सल्ला: पांढरी माशीच्या एकात्मिक नियंत्रणासाठी विस्तार कृषी तज्ञाशी बोला.",

  "Numerous small, circular lesions with dark brown margins and sunken grayish-white centers.":
    "अनेक छोटे गोल ठिपके, कडा गडद तपकिरी आणि मध्य खोल राखाडी-पांढरा.",
  "Tiny black fruiting bodies (pycnidia) visible inside lesion centers.":
    "ठिपक्याच्या मध्यात छोटे काळे फलन-पिंड (pycnidia) दिसतात.",
  "Progressive defoliation from bottom leaves upwards.":
    "खालच्या पानांपासून वरपर्यंत पाने गळत जातात.",
  "Fungus *Septoria lycopersici*, overwintering in Solanaceous weed debris and splashing onto lower foliage.":
    "बुरशी *Septoria lycopersici*. ही बटाटा कुळाच्या तणांच्या अवशेषात राहते आणि शिडकाव्यातून खालच्या पानांवर येते.",
  "Practice deep summer plowing to bury crop residues.":
    "उन्हाळ्यात खोल नांगरणी करा, म्हणजे पिकाचे अवशेष गाडले जातील.",
  "Stake and cage plants to elevate foliage off ground level.":
    "रोपांना आधार आणि जाळी द्या, म्हणजे पाने जमिनीपासून वर राहतील.",
  "Maintain clean field borders free of nightshade family weeds.":
    "शेताची बांध बटाटा कुळाच्या तणांपासून स्वच्छ ठेवा.",
  "Prune infected leaves from ground up to 30 cm height.":
    "जमिनीपासून 30 सेमी उंचीपर्यंतची आजारी पाने कापा.",
  "Bio-application of *Trichoderma harzianum* foliar wash.":
    "पानांवर *Trichoderma harzianum* ची जैव फवारणी.",
  "Advisory: Seek advice from local crop protection personnel for appropriate fungicide rotation.":
    "सल्ला: औषध आळीपाळीने वापरण्यासाठी स्थानिक पीक संरक्षण अधिकाऱ्याकडे विचारा.",

  "Dark brown, angular spots with prominent concentric rings on older potato leaflets.":
    "बटाट्याच्या जुन्या पानांवर गडद तपकिरी, कोनाकार ठिपके आणि स्पष्ट गोल कडे.",
  "Affected leaves turn chlorotic, senesce prematurely, and cling to the plant stem.":
    "आजारी पाने पिवळी होऊन लवकर सुकतात आणि खोडाला चिकटून राहतात.",
  "Sunken, irregular, dry dark rot on tuber skins.":
    "बटाट्याच्या सालीवर खोल, अनियमित, कोरडा गडद कुज.",
  "Fungus *Alternaria solani*, exacerbated by plant stress, nutrient deficiency, and wet/dry humidity cycles.":
    "बुरशी *Alternaria solani*. रोपाचा ताण, खताची कमतरता आणि आळीपाळीने कोरडे-ओले हवामान हे वाढवते.",
  "Use certified disease-free seed tubers.":
    "प्रमाणित रोगमुक्त बियाणे बटाटे लावा.",
  "Ensure balanced fertilization; avoid nitrogen deficits during tuber bulking.":
    "संतुलित खत द्या. बटाटा वाढताना नत्राची कमतरता येऊ देऊ नका.",
  "Maintain consistent soil moisture; avoid prolonged water deficit followed by heavy flood irrigation.":
    "ओलावा सारखा ठेवा. दीर्घ कोरडेपणानंतर एकदम खूप पाणी देऊ नका.",
  "De-haulm (remove vegetative tops) 10-14 days prior to harvest to prevent tuber skinning and spore contact.":
    "काढणीच्या 10–14 दिवस आधी वरची वेल कापा, म्हणजे बटाट्याची साल आणि बीजाणू एकत्र येणार नाहीत.",
  "Bio-control: Seed tuber treatment with *Trichoderma viride* formulation (4-5 g/kg seed).":
    "जैव नियंत्रण: बियाणे बटाटे *Trichoderma viride* ने उपचारित करा (4–5 ग्रॅम प्रति किलो).",
  "Advisory: Consult local KVK agronomists for recommended canopy protective sprays.":
    "सल्ला: पानांच्या संरक्षणाच्या फवारणीसाठी स्थानिक कृषी विज्ञान केंद्राकडे विचारा.",

  "Water-soaked dark lesions appearing at leaf margins and leaf tips.":
    "पानाच्या कडा आणि टोकावर पाण्याने भिजलेले गडद ठिपके.",
  "Rapid collapse of foliage during cold, moist weather (temperature 10-20°C, RH > 90%).":
    "थंड ओलसर हवामानात (10–20°C, आर्द्रता 90% पेक्षा जास्त) पाने अचानक कोमजतात.",
  "Coppery-brown dry granular rot extending into the tuber flesh.":
    "तांब्यासारखा तपकिरी कोरडा दाणेदार कुज बटाट्याच्या गराला जातो.",
  "Oomycete *Phytophthora infestans*, primary threat to potato yields worldwide.":
    "*Phytophthora infestans*. जगभर बटाट्याच्या उत्पादनाला हा मोठा धोका आहे.",
  "Plant certified disease-free seed tubers from verified cool-climate seed zones.":
    "थंड प्रमाणित बियाणे क्षेत्राचे रोगमुक्त बियाणे बटाटे लावा.",
  "Plant resistant potato varieties recommended by ICAR-CPRI (Central Potato Research Institute).":
    "ICAR-CPRI (केंद्रीय बटाटा संशोधन संस्था) ने सुचवलेल्या रोगप्रतिरोधक जाती लावा.",
  "Proper earthing-up (hilling) to create a protective soil layer over developing tubers.":
    "बटाट्यावर माती चढवा, म्हणजे वाढणाऱ्या कंदांवर मातीचा थर राहील.",
  "Destroy cull piles and self-sown potato tubers before seasonal planting.":
    "हंगामाच्या लागवडीआधी फेकलेल्या बटाट्याचे ढीग आणि आपोआप उगवलेले बटाटे नष्ट करा.",
  "Prompt de-haulming when disease reaches threshold to safeguard underground tubers.":
    "रोग मर्यादेवर आला की ताबडतोब वरची वेल कापा, म्हणजे जमिनीखालील बटाटा वाचेल.",
  "Advisory: Immediately follow local ICAR-CPRI late blight forecasting service alerts.":
    "सल्ला: ICAR-CPRI ची उशिरा करपा इशारा ताबडतोब पाळा.",

  "Small, oval to elongate, powdery cinnamon-brown pustules (uredinia) on both upper and lower leaf surfaces.":
    "पानाच्या वर आणि खाली छोटे, लंबवर्तुळाकार ते लांब, दालचिनीसारखे तपकिरी भुकटीचे फोड.",
  "Pustules turn dark brownish-black late in the season as teliospores form.":
    "हंगामाच्या शेवटी हे फोड गडद तपकिरी-काळे होतात.",
  "Premature drying and chlorosis of heavily pustuled leaf tissue.":
    "खूप फोड असलेले पान लवकर सुकते आणि पिवळे होते.",
  "Fungus *Puccinia sorghi*, favored by moderate temperatures (16-25°C) and high relative humidity.":
    "बुरशी *Puccinia sorghi*. 16–25°C आणि जास्त आर्द्रतेत ही वाढते.",
  "Plant resistant hybrids or composites certified for regional adaptability.":
    "तुमच्या विभागासाठी प्रमाणित रोगप्रतिरोधक संकरित किंवा कंपोझिट लावा.",
  "Early planting to allow crop maturity before peak airborne spore flights.":
    "लवकर पेरा, म्हणजे हवेतील बीजाणूंच्या गर्दीआधी पीक पक्व होईल.",
  "Maintain optimal crop nutrition (balanced potash application helps plant resistance).":
    "संतुलित खत ठेवा. संतुलित पालाश रोपाची सहनशक्ती वाढवते.",
  "Foliar spray with biological formulations or bio-stimulants upon first pustule detection.":
    "पहिले फोड दिसताच पानांवर जैविक औषध किंवा बायो-स्टिम्युलंट फवारा.",
  "Advisory: Consult agricultural university extension experts for economic threshold evaluations.":
    "सल्ला: फवारणी आर्थिकदृष्ट्या केव्हा हवी, हे कृषी विद्यापीठाच्या तज्ञांकडे विचारा.",

  "Long, elliptical, grayish-green or tan cigar-shaped lesions (3-15 cm long).":
    "लांब, लंबवर्तुळाकार, राखाडी-हिरवे किंवा तपकिरी सिगारसारखे ठिपके (3–15 सेमी).",
  "Lesions develop dark olive-colored fungal sporulation during damp mornings.":
    "ओल्या सकाळी या ठिपक्यांवर गडद ऑलिव्ह रंगाची बुरशी येते.",
  "Entire leaves wither and die, giving the canopy a burnt or blighted appearance.":
    "संपूर्ण पाने सुकून मरतात आणि शेत जळाल्यासारखे दिसते.",
  "Fungus *Exserohilum turcicum*, surviving in corn residue and spreading via wind and rain-splash in humid weather.":
    "बुरशी *Exserohilum turcicum*. ही मक्याच्या अवशेषात राहते आणि ओलाव्याने वारा व पावसाच्या शिडकाव्यातून पसरते.",
  "Incorporate crop residues by deep tillage after harvest.":
    "कापणीनंतर खोल नांगरणीने अवशेष जमिनीत मिसळा.",
  "Rotate corn with non-grass crops (soybean, legumes, cowpea).":
    "मक्यानंतर गवत कुळाऐवजी सोयाबीन, कडधान्य किंवा चवळी लावा.",
  "Select resistant cultivars recommended by Indian Institute of Maize Research (ICAR-IIMR).":
    "भारतीय मका संशोधन संस्थेने (ICAR-IIMR) सुचवलेल्या रोगप्रतिरोधक जाती लावा.",
  "Monitor fields regularly around flowering (tasseling/silking stage).":
    "फुलोऱ्याच्या सुमारास (नर कणसाळी आणि रेशीम) शेत नियमित पहा.",
  "Bio-fungicide spray: *Pseudomonas fluorescens* (0.2%) at first sign of lower leaf lesions.":
    "जैव बुरशीनाशक: खालच्या पानांवर पहिला ठिपका दिसताच *Pseudomonas fluorescens* (0.2%) फवारा.",
  "Advisory: Contact your local agricultural extension service if lesions appear on the ear leaf before silking.":
    "सल्ला: रेशीम येण्याआधी कणीस असलेल्या पानावर ठिपका दिसला तर स्थानिक कृषी विस्तार सेवेला कळवा.",

  "Small, water-soaked, blistering spots on leaves that turn dark brown with pale centers.":
    "पानांवर छोटे, पाण्याने भिजलेले फोड, जे गडद तपकिरी होतात आणि मध्य फिकट राहतो.",
  "Substantial defoliation exposing bell peppers to sunscald.":
    "खूप पाने गळल्याने ढोबळी मिरची उन्हात जळते.",
  "Rough, raised, warty scabs on fruit surfaces.":
    "फळाच्या पृष्ठभागावर खडबडीत, उंच, मस्स्यासारखे डाग.",
  "Bacterium *Xanthomonas euvesicatoria*, favored by warm, humid, rainy weather.":
    "जिवाणू *Xanthomonas euvesicatoria*. उष्ण, दमट आणि पावसाळी हवामानात वाढतो.",
  "Sow certified pathogen-free pepper seed.":
    "प्रमाणित रोगमुक्त मिरचीचे बियाणे पेरा.",
  "Do not sprinkle water onto pepper foliage; use furrow or drip systems.":
    "मिरचीच्या पानांवर तुषार देऊ नका. सरी किंवा ठिबकने पाणी द्या.",
  "Rotate out of Solanaceae crops for minimum two seasons.":
    "किमान दोन हंगाम बटाटा कुळाचे पीक लावू नका.",
  "Sanitize implements between plant rows.":
    "ओळ बदलताना अवजारे स्वच्छ करा.",
  "Foliar application of bio-agent *Bacillus pumilus* or copper-mancozeb tank mixes according to extension advisory.":
    "सल्ल्यानुसार पानांवर *Bacillus pumilus* किंवा कॉपर-मॅंकोझेब फवारा.",
  "Advisory: Seek guidance from your horticultural extension officer for approved regional bactericides.":
    "सल्ला: तुमच्या विभागातील मंजूर जिवाणू औषधासाठी फळबाग अधिकाऱ्याकडे विचारा.",

  "Olive-green, velvety circular spots on leaves with fuzzy or feathered margins.":
    "पानांवर ऑलिव्ह-हिरवे, मखमली गोल ठिपके, कडा अस्पष्ट.",
  "Lesions darken, become metallic olive-black, and puckered/distorted.":
    "ठिपके गडद, चमकदार ऑलिव्ह-काळे होतात आणि पान आकसते.",
  "Dark, corky scabs on apple skin causing cracked, deformed fruit.":
    "सफरचंदाच्या सालीवर गडद कॉर्कसारखे डाग, फळ तडते आणि आकार बिघडतो.",
  "Fungus *Venturia inaequalis*, overwintering in fallen leaves on orchard floors.":
    "बुरशी *Venturia inaequalis*. ही बागेतील गळलेल्या पानांत हिवाळा काढते.",
  "Prune tree canopy annually to permit sunlight penetration and rapid leaf drying.":
    "दरवर्षी छत छाटा, म्हणजे ऊन पोहोचेल आणि पाने लवकर सुकतील.",
  "Shred or rake and compost fallen autumn orchard leaves with urea solution to accelerate decomposition.":
    "शरद ऋतूतील गळलेली पाने गोळा करून युरिया द्रावणासह खत करा, म्हणजे ती लवकर कुजतील.",
  "Plant scab-resistant apple cultivars.":
    "खरुजप्रतिरोधक सफरचंद जाती लावा.",
  "Orchard floor sanitation is critical to eliminate overwintering ascospore sources.":
    "बागेची जमीन स्वच्छ ठेवणे गरजेचे आहे, म्हणजे हिवाळ्यात राहिलेले बीजाणू संपतील.",
  "Bio-fungicide applications of *Serenade* (*Bacillus subtilis*) or horticultural oils during bud break.":
    "कळी फुटताना *Serenade* (*Bacillus subtilis*) किंवा फळबाग तेल लावा.",
  "Advisory: Follow local horticulture university apple spray schedules for green tip and petal fall stages.":
    "सल्ला: हिरवी टोक आणि पाकळी गळण्याच्या अवस्थेसाठी स्थानिक फळबाग विद्यापीठाचे फवारणी वेळापत्रक पाळा.",

  "Frogeye leaf spots: circular lesions with light brown centers and distinct dark purple margins.":
    "बेडकाच्या डोळ्यासारखे ठिपके: मध्य फिकट तपकिरी, कडा स्पष्ट गडद जांभळी.",
  "Firm, dry rot on fruits with alternating light and dark concentric brown bands.":
    "फळावर टणक कोरडा कुज, फिकट आणि गडद तपकिरी गोल कडे आळीपाळीने.",
  "Sunken reddish-brown cankers on branches and tree trunks.":
    "फांद्या आणि खोडावर खोल लाल-तपकिरी कर्कर.",
  "Fungus *Botryosphaeria obtusa*, infecting through bark wounds, fire blight cankers, and mechanical cuts.":
    "बुरशी *Botryosphaeria obtusa*. सालीच्या जखमा, फायर ब्लाइटचे कर्कर आणि छाटणीच्या जखमांतून शिरते.",
  "Prune out dead wood, fire blight strikes, and mummified fruits during winter dormancy.":
    "हिवाळ्याच्या सुप्तावस्थेत सुकी लाकूड, फायर ब्लाइटच्या फांद्या आणि वाळलेली फळे कापा.",
  "Remove all prunings from the orchard; burn or deep bury them.":
    "कापलेल्या फांद्या बागेतून काढा. जाळा किंवा खोल पुरा.",
  "Avoid damaging tree bark with pruning shears or machinery.":
    "कात्री किंवा यंत्राने झाडाची साल फोडू नका.",
  "Sanitize pruning cuts with an approved horticultural tree wound sealant.":
    "कापलेल्या जागी मंजूर फळबाग जखम-सील लावा.",
  "Maintain tree vigor through balanced soil testing and irrigation.":
    "माती तपासणी आणि संतुलित पाण्याने झाड जोमदार ठेवा.",
  "Advisory: Consult regional pomology extension officers for dormant spray recommendations.":
    "सल्ला: सुप्त अवस्थेच्या फवारणीसाठी विभागीय फळशास्त्र अधिकाऱ्याकडे विचारा.",

  "Bright yellow-orange or reddish circular spots on upper leaf surfaces.":
    "पानाच्या वरच्या पृष्ठभागावर चमकदार पिवळे-नारिंगी किंवा लालसर गोल ठिपके.",
  "Cluster cups (aecia) producing tube-like projections on the underside of leaf spots.":
    "ठिपक्यांच्या खाली नळीसारखे उंचवटे (aecia).",
  "Fruit distortion with orange-yellow ring lesions.":
    "फळाचा आकार बिघडणे आणि नारिंगी-पिवळ्या कड्यांचे डाग.",
  "Heteroecious rust fungus *Gymnosporangium juniperi-virginianae*, requiring both apple and Eastern red cedar/juniper trees to complete its life cycle.":
    "गंज बुरशी *Gymnosporangium juniperi-virginianae*. जीवनचक्र पूर्ण होण्यासाठी सफरचंद आणि लाल देवदार किंवा जुनिपर ही दोन्ही झाडे लागतात.",
  "Remove cedar/juniper trees within a 500-meter radius of the apple orchard where practical.":
    "शक्य असल्यास सफरचंद बागेच्या 500 मीटरच्या आत देवदार किंवा जुनिपरची झाडे काढा.",
  "Prune out rust galls ('cedar apples') on nearby junipers before spring rains.":
    "वसंत पावसाआधी जवळच्या जुनिपरवरील गंज गाठी ('cedar apples') छाटा.",
  "Select rust-resistant apple cultivars.":
    "गंजप्रतिरोधक सफरचंद जाती निवडा.",
  "Inspect junipers in early spring for brown galls with orange gelatinous horns.":
    "वसंताच्या सुरुवातीला जुनिपरवर तपकिरी गाठी आणि नारिंगी जेलीसारखी शिंगे पहा.",
  "Apply sulfur-based or bio-fungicide protective foliar cover during pink bud to petal fall.":
    "गुलाबी कळी ते पाकळी गळण्यापर्यंत गंधक किंवा जैव बुरशीनाशकाचा संरक्षक थर पानांवर लावा.",
  "Advisory: Contact your regional horticulture advisory desk for gall emergence alerts.":
    "सल्ला: गाठी येण्याच्या सूचनांसाठी विभागीय फळबाग सल्ला केंद्राशी संपर्क करा.",

  "Spindle-shaped (eye-shaped) lesions with gray/whitish centers and brown or reddish-brown borders on leaves.":
    "पानांवर डोळ्यासारखे ठिपके, मध्य राखाडी किंवा पांढरा आणि कडा तपकिरी किंवा लाल-तपकिरी.",
  "Neck blast: dark necrotic lesions at the panicle neck causing 'empty heads' (white heads).":
    "मान ब्लास्ट: लोंबीच्या मानेवर गडद मेलेले ठिपके, त्यामुळे रिकाम्या पांढऱ्या लोंब्या होतात.",
  "Node blast: nodal rotting causing culms to lodge.":
    "पेरी ब्लास्ट: पेरी कुजल्याने खोड लोळते.",
  "Fungus *Magnaporthe oryzae* (*Pyricularia oryzae*), devastating in low night temperatures (18-20°C) with high relative humidity (>90%) and excessive nitrogen fertilization.":
    "बुरशी *Magnaporthe oryzae* (*Pyricularia oryzae*). रात्रीचे तापमान 18–20°C, आर्द्रता 90% पेक्षा जास्त आणि खूप नत्र असल्यास ही मोठे नुकसान करते.",
  "Use blast-resistant varieties recommended by ICAR-NRRI (National Rice Research Institute).":
    "ICAR-NRRI (राष्ट्रीय भात संशोधन संस्था) ने सुचवलेल्या ब्लास्टप्रतिरोधक जाती लावा.",
  "Avoid excessive or split-less nitrogen applications; follow Soil Health Card recommendations.":
    "खूप किंवा एकदम सर्व नत्र देऊ नका. मृदा आरोग्य कार्ड पाळा.",
  "Maintain adequate water depth in paddy fields; avoid severe water stress.":
    "भातशेतात पुरेसे पाणी ठेवा. कडक कोरडे पडू देऊ नका.",
  "Treat seed with *Pseudomonas fluorescens* (10 g/kg seed) before sowing.":
    "पेरणीआधी बियाणे *Pseudomonas fluorescens* ने उपचारित करा (10 ग्रॅम प्रति किलो).",
  "Foliar spray with *P. fluorescens* (0.2%) at booting and heading stages.":
    "आंतरबाह्य आणि लोंबी येताना *P. fluorescens* (0.2%) पानांवर फवारा.",
  "Advisory: Consult local state agriculture department officers or KVK for registered blast bio-control and IPM protocols.":
    "सल्ला: नोंदणीकृत ब्लास्ट जैव नियंत्रण आणि आयपीएमसाठी राज्य कृषी विभाग किंवा कृषी विज्ञान केंद्राकडे विचारा.",

  "Small, oval to circular, sesame seed-shaped brown spots evenly distributed on leaf blades.":
    "पानावर छोटे, तीळासारखे तपकिरी ठिपके, संपूर्ण पानावर सारखे पसरलेले.",
  "Mature lesions develop light brown to gray centers with dark brown borders.":
    "जुन्या ठिपक्यांचा मध्य फिकट तपकिरी किंवा राखाडी आणि कडा गडद तपकिरी असते.",
  "Black discoloration and shriveled grains on affected panicles.":
    "बाधित लोंब्यांवरील दाणे काळे आणि आकसलेले असतात.",
  "Fungus *Bipolaris oryzae*, strongly correlated with nutrient-depleted, sandy, or potash-deficient soils ('poor man's disease').":
    "बुरशी *Bipolaris oryzae*. कमकुवत, वाळूमय किंवा पालाश कमी असलेल्या जमिनीशी ही जोडली आहे.",
  "Soil testing and correction of micronutrient deficiencies (especially potassium, zinc, and silicon).":
    "माती तपासून सूक्ष्म अन्नद्रव्ये, विशेषतः पालाश, जस्त आणि सिलिकॉन, पूर्ण करा.",
  "Use certified disease-free seeds; practice hot water seed treatment (52-54°C for 10-12 minutes).":
    "प्रमाणित रोगमुक्त बियाणे लावा. गरम पाण्याने बियाणे उपचार करा (52–54°C वर 10–12 मिनिटे).",
  "Green manuring with *Sesbania* (Dhaincha) to enhance soil organic matter.":
    "जमिनीतील सेंद्रिय पदार्थ वाढवण्यासाठी ताग (*Sesbania*) चे हिरवळीचे खत द्या.",
  "Apply potash in split doses along with recommended balanced NPK.":
    "सुचवलेल्या संतुलित एनपीकेसह पालाश हप्त्यांनी द्या.",
  "Seed treatment with *Trichoderma viride* (4 g/kg seed).":
    "बियाणे *Trichoderma viride* ने उपचारित करा (4 ग्रॅम प्रति किलो).",
  "Advisory: Contact your local agricultural extension service for soil amendment and micronutrient recommendations.":
    "सल्ला: जमीन सुधारणा आणि सूक्ष्म अन्नद्रव्यांसाठी स्थानिक कृषी विस्तार सेवेशी संपर्क करा.",

  "Leaf exhibits vibrant, uniform green coloration without necrotic lesions.":
    "पान एकसारखे चमकदार हिरवे आहे, मेलेले ठिपके नाहीत.",
  "Healthy venation and normal leaf morphology.":
    "शिरा निरोगी आहेत आणि पानाचा आकार सामान्य आहे.",
  "Absence of fungal pustules, chlorotic halos, or viral mosaic mottling.":
    "बुरशीचे फोड, पिवळे वर्तुळ किंवा विषाणूचे चितकबडे ठिपके नाहीत.",
  "Plant exhibits normal physiological development and vigorous canopy growth.":
    "रोप सामान्य वाढत आहे आणि पाने दाट आहेत.",
  "Continue balanced crop nutrition based on soil test recommendations.":
    "माती तपासणीनुसार संतुलित खत सुरू ठेवा.",
  "Maintain optimal irrigation schedules to prevent drought or waterlogging stress.":
    "पाणी असे द्या की कोरडे पडणार नाही आणि शेत भरूनही जाणार नाही.",
  "Conduct routine weekly field scouting to catch early pest or pathogen arrivals.":
    "दर आठवड्याला शेत पहा, म्हणजे कीड किंवा रोग सुरुवातीला लक्षात येईल.",
  "Keep field perimeter free of volunteer weeds that act as alternate hosts.":
    "बांध अशा तणांपासून स्वच्छ ठेवा जी रोगाला आसरा देतात.",
  "Ensure proper crop canopy spacing and light penetration.":
    "रोपांमध्ये जागा ठेवा, म्हणजे प्रकाश आत पोहोचेल.",
  "Maintain good soil drainage and healthy root respiration.":
    "पाण्याचा निचरा चांगला ठेवा, म्हणजे मुळे श्वास घेतील.",
  "Preserve beneficial insects (predatory mites, ladybird beetles, lacewings).":
    "उपयुक्त कीटक जपा: शिकारी माइट, लेडीबर्ड आणि लेसविंग.",
  "No immediate chemical or curative intervention required.":
    "आत्ता औषधाची गरज नाही.",
  "Continue monitoring field every 5 to 7 days.":
    "दर 5 ते 7 दिवसांनी शेत पाहत राहा.",
  "Log this scan in your history to maintain seasonal health tracking records.":
    "हंगामाचा हिशेब ठेवण्यासाठी ही तपासणी इतिहासात ठेवा.",

  "Visual features could not be matched with high confidence to known disease patterns.":
    "दिसलेली लक्षणे ज्ञात रोगाशी पूर्ण विश्वासाने जुळली नाहीत.",
  "Image may have irregular lighting, shadow obscuration, or atypical background elements.":
    "फोटोत प्रकाश असमान असू शकतो, सावली पडू शकते, किंवा मागील गोष्टी वेगळ्या असू शकतात.",
  "Symptoms may represent non-pathogenic abiotic stress (sunscald, nutrient imbalance, wind burn).":
    "हा रोग नसून उन्हाची जळ, खताचा असमतोल किंवा वाऱ्याने होणारी जळ असू शकते.",
  "Low model confidence (< 60%) or unfamiliar crop/symptom pattern.":
    "मॉडेलचा विश्वास 60% पेक्षा कमी आहे, किंवा हे पीक किंवा लक्षण त्याला माहीत नाही.",
  "Take another scan in bright, indirect, natural daytime lighting.":
    "दिवसाच्या तेज, थेट न पडणाऱ्या प्रकाशात आणखी एक फोटो घ्या.",
  "Position the device 15-25 cm from a single symptomatic leaf against a clean neutral background.":
    "एक आजारी पानापासून 15–25 सेमी दूर, स्वच्छ साध्या पार्श्वभूमीवर फोन धरा.",
  "Check whether the crop species is supported in the system catalog.":
    "हे पीक प्रणालीच्या यादीत आहे का ते पहा.",
  "Avoid applying broad-spectrum pesticides without confirmed diagnostic identification.":
    "रोग निश्चित झाल्याशिवाय व्यापक परिणाम करणारे औषध टाकू नका.",
  "Examine both upper and lower leaf surfaces for microscopic pests or mite webs.":
    "पानाच्या वर आणि खाली छोटे कीटक किंवा माइटचे जाळे पहा.",
  "Collect 2-3 fresh leaf samples in a clean paper bag for expert in-person evaluation.":
    "तज्ञाला दाखवण्यासाठी 2–3 ताजी पाने स्वच्छ कागदी पिशवीत ठेवा.",
  "Retake scan with closer focus on the affected leaf area.":
    "आजारी भागावर जवळून फोकस करून फोटो पुन्हा घ्या.",
  "Consult your nearest Krishi Vigyan Kendra (KVK) or district agricultural extension desk for certified lab diagnosis.":
    "पक्क्या प्रयोगशाळा तपासणीसाठी जवळच्या कृषी विज्ञान केंद्रात किंवा जिल्हा कृषी विस्तार कक्षात जा.",

  "Isolate or prune visibly infected lower foliage to reduce inoculum spread.":
    "दिसणारी आजारी खालची पाने वेगळी करा किंवा छाटा, म्हणजे रोग कमी पसरेल.",
  "Avoid overhead sprinkler irrigation; keep the canopy dry.":
    "वरून तुषार सिंचन करू नका. पाने कोरडी ठेवा.",
  "Consult local extension officer / Krishi Vigyan Kendra for approved bio-control formulations.":
    "मंजूर जैव नियंत्रण औषधासाठी स्थानिक कृषी अधिकारी किंवा कृषी विज्ञान केंद्राकडे विचारा.",

  "Visible symptomatic changes affecting foliar photosynthetic efficiency.":
    "पानांत असे बदल दिसत आहेत जे त्यांची अन्न तयार करण्याची क्षमता कमी करतात.",
  "Use certified disease-resistant seeds and clean planting materials.":
    "प्रमाणित रोगप्रतिरोधक बियाणे आणि स्वच्छ लागवड साहित्य वापरा.",
  "Implement multi-season crop rotation away from the host plant family.":
    "अनेक हंगाम त्याच कुळाचे पीक लावू नका.",
  "Maintain optimal spacing for good canopy airflow and sanitation.":
    "हवा आणि स्वच्छतेसाठी रोपांमध्ये योग्य अंतर ठेवा.",
  "Prune infected plant portions with sterilized shears; avoid spreading debris.":
    "आजारी भाग स्वच्छ केलेल्या कात्रीने कापा. कचरा इकडेतिकडे पसरवू नका.",
  "Avoid handling plants during wet mornings to prevent bacterial/fungal transfer.":
    "ओल्या सकाळी रोपे हाताळू नका, म्हणजे जिवाणू किंवा बुरशी पसरणार नाही.",
  "Apply registered bio-protectants (e.g., Trichoderma or Neem-based extracts) as preventive drench.":
    "बचावासाठी नोंदणीकृत जैव रक्षक (उदा. ट्रायकोडर्मा किंवा निंबाचा अर्क) जमिनीत द्या.",
  "Consult your local agricultural extension service or university helpline with sample photos for localized chemical or biological treatment advisory.":
    "स्थानिक औषध किंवा जैविक उपचारासाठी नमुना फोटोसह कृषी विस्तार सेवा किंवा विद्यापीठ हेल्पलाइनला विचारा.",
};

const TABLES: Partial<Record<Lang, Record<string, string>>> = { hi: leafHi, mr: leafMr };

const OBSERVED = /^Observed leaf discoloration and structural abnormalities consistent with (.+)\.$/;
const SUSPECTED = /^Suspected plant pathogen affecting (.+)\.$/;

export function useLeafText() {
  const { i18n } = useTranslation();
  const lang = normalizeLang(i18n.resolvedLanguage || i18n.language);
  return (text?: string | null) => {
    if (!text) return "";
    const table = TABLES[lang];
    if (!table) return text;
    if (table[text]) return table[text];
    if (fieldLeafText[text]) return fieldLeafText[text][lang === "hi" ? 0 : 1];
    const observed = text.match(OBSERVED);
    if (observed) {
      const name = table[observed[1]] || observed[1];
      return lang === "hi"
        ? `${name} से मेल खाता पत्तियों का रंग बदल और बनावट में बदलाव दिखा।`
        : `${name} शी जुळणारा पानांचा रंग बदल आणि आकारातील बदल दिसला.`;
    }
    const suspected = text.match(SUSPECTED);
    if (suspected) {
      return lang === "hi"
        ? `${suspected[1]} को प्रभावित करने वाला संभावित रोगजनक।`
        : `${suspected[1]} ला बाधित करणारा संशयित रोगकारक.`;
    }
    return text;
  };
}
