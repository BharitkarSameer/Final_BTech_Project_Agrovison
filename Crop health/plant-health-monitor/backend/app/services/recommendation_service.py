"""
backend/app/services/recommendation_service.py
----------------------------------------------
Agricultural disease recommendation and advisory knowledge base.
Provides verified information aligned with ICAR (Indian Council of Agricultural Research)
and agricultural extension guidelines.
Prioritizes cultural sanitation, biological control, and safe preventive practices.
Avoids speculative or unsupported chemical prescriptions.
"""

# Agricultural Knowledge Base
DISEASE_KNOWLEDGE_BASE = {
    # Tomato Diseases
    ("Tomato", "Early blight"): {
        "symptoms": [
            "Concentric dark rings ('target spots') on older lower leaves.",
            "Yellow halo surrounding brown necrotic lesions.",
            "Stem collar rot in young seedlings and dark sunken lesions near fruit stems."
        ],
        "causes": "Fungal pathogen *Alternaria solani*, thriving in warm temperatures (24-29°C) and high humidity or frequent overhead rain/irrigation.",
        "preventive_measures": [
            "Use certified disease-free seeds and certified resistant cultivars.",
            "Practice a 3-year crop rotation avoiding Solanaceous crops (potato, pepper, eggplant).",
            "Maintain wider plant spacing (60 x 45 cm) to facilitate air circulation and rapid canopy drying.",
            "Apply organic mulch around plant bases to prevent soil-splash of fungal spores onto foliage."
        ],
        "management_practices": [
            "Prune and destroy infected lower leaves immediately at first onset; do not compost diseased leaves.",
            "Avoid overhead irrigation; use drip irrigation to keep foliage dry.",
            "Bio-control: Apply preventive bio-fungicides like *Trichoderma viride* or *Pseudomonas fluorescens* as soil drench / foliar spray.",
            "Advisory: For severe outbreaks, consult your local Krishi Vigyan Kendra (KVK) or agricultural extension officer for recommended registered fungicides."
        ]
    },
    ("Tomato", "Late blight"): {
        "symptoms": [
            "Irregular, water-soaked, pale green to brown lesions rapidly expanding on foliage.",
            "White, cottony fungal growth on the undersides of leaves during humid conditions.",
            "Dark, firm, leathery brown rot on green or ripe tomato fruits."
        ],
        "causes": "Oomycete pathogen *Phytophthora infestans*, spreading rapidly under cool (15-20°C), wet, foggy, or overcast weather.",
        "preventive_measures": [
            "Destroy volunteer tomato and potato plants which serve as primary infection reservoirs.",
            "Select cultivars with demonstrated resistance to late blight.",
            "Avoid planting near potato fields or in low-lying frost pockets with poor air drainage."
        ],
        "management_practices": [
            "Uproot and bury heavily infected plants to protect neighboring crops.",
            "Cease all sprinkler or overhead irrigation immediately.",
            "Preventive biological control: Foliar spray of *Bacillus subtilis* formulations.",
            "Advisory: Late blight can destroy fields within days; report to your nearest agricultural university extension desk immediately for regional management alerts."
        ]
    },
    ("Tomato", "Bacterial spot"): {
        "symptoms": [
            "Small (less than 3mm), dark brown to black, water-soaked circular spots on leaves.",
            "Leaf spots turn brown and dry with a slight greasy sheen; leaves may turn yellow and drop.",
            "Small raised scab-like blisters on fruits with haloed margins."
        ],
        "causes": "Bacterial complex (*Xanthomonas perforans* and related species), spread by seed contamination, wind-driven rain, and field worker tools.",
        "preventive_measures": [
            "Use hot-water treated or certified pathogen-free seeds.",
            "Sanitize trellising stakes, pruning shears, and nursery trays with disinfectant.",
            "Never work in tomato fields when leaves are wet to prevent mechanical transmission."
        ],
        "management_practices": [
            "Remove severely spotted lower leaves during dry sunny afternoons.",
            "Foliar spray of 5% Neem Seed Kernel Extract (NSKE) as an organic deterrent.",
            "Advisory: Consult local agricultural extension specialists regarding registered copper-based bactericides and spray timings."
        ]
    },
    ("Tomato", "Tomato Yellow Leaf Curl Virus"): {
        "symptoms": [
            "Marked upward curling and cup-shaped rolling of leaflet margins.",
            "Interveinal chlorosis (yellowing) with stunted, bunched terminal shoots ('bushy appearance').",
            "Severe flower abortion and failure of fruit set."
        ],
        "causes": "Begomovirus (*TYLCV*) transmitted exclusively by the Silverleaf Whitefly (*Bemisia tabaci*). Not seed-transmitted.",
        "preventive_measures": [
            "Install 40-50 mesh insect-proof netting in seedling nurseries.",
            "Erect yellow sticky traps (15-20 traps/acre) to monitor and mass-trap whitefly vectors.",
            "Plant barrier crops like maize, sorghum, or pearl millet around tomato plots."
        ],
        "management_practices": [
            "Rogue out and destroy viral-infected plants within the first 30 days of transplanting.",
            "Spray neem-based formulations (Azadirachtin 10,000 ppm) at 2-3 ml/L for whitefly nymph management.",
            "Advisory: Consult your extension agronomist for IPM-compliant vector control strategies."
        ]
    },
    ("Tomato", "Septoria leaf spot"): {
        "symptoms": [
            "Numerous small, circular lesions with dark brown margins and sunken grayish-white centers.",
            "Tiny black fruiting bodies (pycnidia) visible inside lesion centers.",
            "Progressive defoliation from bottom leaves upwards."
        ],
        "causes": "Fungus *Septoria lycopersici*, overwintering in Solanaceous weed debris and splashing onto lower foliage.",
        "preventive_measures": [
            "Practice deep summer plowing to bury crop residues.",
            "Stake and cage plants to elevate foliage off ground level.",
            "Maintain clean field borders free of nightshade family weeds."
        ],
        "management_practices": [
            "Prune infected leaves from ground up to 30 cm height.",
            "Bio-application of *Trichoderma harzianum* foliar wash.",
            "Advisory: Seek advice from local crop protection personnel for appropriate fungicide rotation."
        ]
    },

    # Potato Diseases
    ("Potato", "Early blight"): {
        "symptoms": [
            "Dark brown, angular spots with prominent concentric rings on older potato leaflets.",
            "Affected leaves turn chlorotic, senesce prematurely, and cling to the plant stem.",
            "Sunken, irregular, dry dark rot on tuber skins."
        ],
        "causes": "Fungus *Alternaria solani*, exacerbated by plant stress, nutrient deficiency, and wet/dry humidity cycles.",
        "preventive_measures": [
            "Use certified disease-free seed tubers.",
            "Ensure balanced fertilization; avoid nitrogen deficits during tuber bulking.",
            "Maintain consistent soil moisture; avoid prolonged water deficit followed by heavy flood irrigation."
        ],
        "management_practices": [
            "De-haulm (remove vegetative tops) 10-14 days prior to harvest to prevent tuber skinning and spore contact.",
            "Bio-control: Seed tuber treatment with *Trichoderma viride* formulation (4-5 g/kg seed).",
            "Advisory: Consult local KVK agronomists for recommended canopy protective sprays."
        ]
    },
    ("Potato", "Late blight"): {
        "symptoms": [
            "Water-soaked dark lesions appearing at leaf margins and leaf tips.",
            "Rapid collapse of foliage during cold, moist weather (temperature 10-20°C, RH > 90%).",
            "Coppery-brown dry granular rot extending into the tuber flesh."
        ],
        "causes": "Oomycete *Phytophthora infestans*, primary threat to potato yields worldwide.",
        "preventive_measures": [
            "Plant certified disease-free seed tubers from verified cool-climate seed zones.",
            "Plant resistant potato varieties recommended by ICAR-CPRI (Central Potato Research Institute).",
            "Proper earthing-up (hilling) to create a protective soil layer over developing tubers."
        ],
        "management_practices": [
            "Destroy cull piles and self-sown potato tubers before seasonal planting.",
            "Prompt de-haulming when disease reaches threshold to safeguard underground tubers.",
            "Advisory: Immediately follow local ICAR-CPRI late blight forecasting service alerts."
        ]
    },

    # Corn / Maize Diseases
    ("Corn (Maize)", "Common rust"): {
        "symptoms": [
            "Small, oval to elongate, powdery cinnamon-brown pustules (uredinia) on both upper and lower leaf surfaces.",
            "Pustules turn dark brownish-black late in the season as teliospores form.",
            "Premature drying and chlorosis of heavily pustuled leaf tissue."
        ],
        "causes": "Fungus *Puccinia sorghi*, favored by moderate temperatures (16-25°C) and high relative humidity.",
        "preventive_measures": [
            "Plant resistant hybrids or composites certified for regional adaptability.",
            "Early planting to allow crop maturity before peak airborne spore flights."
        ],
        "management_practices": [
            "Maintain optimal crop nutrition (balanced potash application helps plant resistance).",
            "Foliar spray with biological formulations or bio-stimulants upon first pustule detection.",
            "Advisory: Consult agricultural university extension experts for economic threshold evaluations."
        ]
    },
    ("Corn (Maize)", "Northern Leaf Blight"): {
        "symptoms": [
            "Long, elliptical, grayish-green or tan cigar-shaped lesions (3-15 cm long).",
            "Lesions develop dark olive-colored fungal sporulation during damp mornings.",
            "Entire leaves wither and die, giving the canopy a burnt or blighted appearance."
        ],
        "causes": "Fungus *Exserohilum turcicum*, surviving in corn residue and spreading via wind and rain-splash in humid weather.",
        "preventive_measures": [
            "Incorporate crop residues by deep tillage after harvest.",
            "Rotate corn with non-grass crops (soybean, legumes, cowpea).",
            "Select resistant cultivars recommended by Indian Institute of Maize Research (ICAR-IIMR)."
        ],
        "management_practices": [
            "Monitor fields regularly around flowering (tasseling/silking stage).",
            "Bio-fungicide spray: *Pseudomonas fluorescens* (0.2%) at first sign of lower leaf lesions.",
            "Advisory: Contact your local agricultural extension service if lesions appear on the ear leaf before silking."
        ]
    },

    # Pepper Bell Diseases
    ("Bell Pepper", "Bacterial spot"): {
        "symptoms": [
            "Small, water-soaked, blistering spots on leaves that turn dark brown with pale centers.",
            "Substantial defoliation exposing bell peppers to sunscald.",
            "Rough, raised, warty scabs on fruit surfaces."
        ],
        "causes": "Bacterium *Xanthomonas euvesicatoria*, favored by warm, humid, rainy weather.",
        "preventive_measures": [
            "Sow certified pathogen-free pepper seed.",
            "Do not sprinkle water onto pepper foliage; use furrow or drip systems.",
            "Rotate out of Solanaceae crops for minimum two seasons."
        ],
        "management_practices": [
            "Sanitize implements between plant rows.",
            "Foliar application of bio-agent *Bacillus pumilus* or copper-mancozeb tank mixes according to extension advisory.",
            "Advisory: Seek guidance from your horticultural extension officer for approved regional bactericides."
        ]
    },

    # Apple Diseases
    ("Apple", "Apple scab"): {
        "symptoms": [
            "Olive-green, velvety circular spots on leaves with fuzzy or feathered margins.",
            "Lesions darken, become metallic olive-black, and puckered/distorted.",
            "Dark, corky scabs on apple skin causing cracked, deformed fruit."
        ],
        "causes": "Fungus *Venturia inaequalis*, overwintering in fallen leaves on orchard floors.",
        "preventive_measures": [
            "Prune tree canopy annually to permit sunlight penetration and rapid leaf drying.",
            "Shred or rake and compost fallen autumn orchard leaves with urea solution to accelerate decomposition.",
            "Plant scab-resistant apple cultivars."
        ],
        "management_practices": [
            "Orchard floor sanitation is critical to eliminate overwintering ascospore sources.",
            "Bio-fungicide applications of *Serenade* (*Bacillus subtilis*) or horticultural oils during bud break.",
            "Advisory: Follow local horticulture university apple spray schedules for green tip and petal fall stages."
        ]
    },
    ("Apple", "Black rot"): {
        "symptoms": [
            "Frogeye leaf spots: circular lesions with light brown centers and distinct dark purple margins.",
            "Firm, dry rot on fruits with alternating light and dark concentric brown bands.",
            "Sunken reddish-brown cankers on branches and tree trunks."
        ],
        "causes": "Fungus *Botryosphaeria obtusa*, infecting through bark wounds, fire blight cankers, and mechanical cuts.",
        "preventive_measures": [
            "Prune out dead wood, fire blight strikes, and mummified fruits during winter dormancy.",
            "Remove all prunings from the orchard; burn or deep bury them.",
            "Avoid damaging tree bark with pruning shears or machinery."
        ],
        "management_practices": [
            "Sanitize pruning cuts with an approved horticultural tree wound sealant.",
            "Maintain tree vigor through balanced soil testing and irrigation.",
            "Advisory: Consult regional pomology extension officers for dormant spray recommendations."
        ]
    },
    ("Apple", "Cedar apple rust"): {
        "symptoms": [
            "Bright yellow-orange or reddish circular spots on upper leaf surfaces.",
            "Cluster cups (aecia) producing tube-like projections on the underside of leaf spots.",
            "Fruit distortion with orange-yellow ring lesions."
        ],
        "causes": "Heteroecious rust fungus *Gymnosporangium juniperi-virginianae*, requiring both apple and Eastern red cedar/juniper trees to complete its life cycle.",
        "preventive_measures": [
            "Remove cedar/juniper trees within a 500-meter radius of the apple orchard where practical.",
            "Prune out rust galls ('cedar apples') on nearby junipers before spring rains.",
            "Select rust-resistant apple cultivars."
        ],
        "management_practices": [
            "Inspect junipers in early spring for brown galls with orange gelatinous horns.",
            "Apply sulfur-based or bio-fungicide protective foliar cover during pink bud to petal fall.",
            "Advisory: Contact your regional horticulture advisory desk for gall emergence alerts."
        ]
    },

    # Rice Diseases (Indian Agriculture / ICAR)
    ("Rice", "Blast"): {
        "symptoms": [
            "Spindle-shaped (eye-shaped) lesions with gray/whitish centers and brown or reddish-brown borders on leaves.",
            "Neck blast: dark necrotic lesions at the panicle neck causing 'empty heads' (white heads).",
            "Node blast: nodal rotting causing culms to lodge."
        ],
        "causes": "Fungus *Magnaporthe oryzae* (*Pyricularia oryzae*), devastating in low night temperatures (18-20°C) with high relative humidity (>90%) and excessive nitrogen fertilization.",
        "preventive_measures": [
            "Use blast-resistant varieties recommended by ICAR-NRRI (National Rice Research Institute).",
            "Avoid excessive or split-less nitrogen applications; follow Soil Health Card recommendations.",
            "Maintain adequate water depth in paddy fields; avoid severe water stress."
        ],
        "management_practices": [
            "Treat seed with *Pseudomonas fluorescens* (10 g/kg seed) before sowing.",
            "Foliar spray with *P. fluorescens* (0.2%) at booting and heading stages.",
            "Advisory: Consult local state agriculture department officers or KVK for registered blast bio-control and IPM protocols."
        ]
    },
    ("Rice", "Brown Spot"): {
        "symptoms": [
            "Small, oval to circular, sesame seed-shaped brown spots evenly distributed on leaf blades.",
            "Mature lesions develop light brown to gray centers with dark brown borders.",
            "Black discoloration and shriveled grains on affected panicles."
        ],
        "causes": "Fungus *Bipolaris oryzae*, strongly correlated with nutrient-depleted, sandy, or potash-deficient soils ('poor man's disease').",
        "preventive_measures": [
            "Soil testing and correction of micronutrient deficiencies (especially potassium, zinc, and silicon).",
            "Use certified disease-free seeds; practice hot water seed treatment (52-54°C for 10-12 minutes).",
            "Green manuring with *Sesbania* (Dhaincha) to enhance soil organic matter."
        ],
        "management_practices": [
            "Apply potash in split doses along with recommended balanced NPK.",
            "Seed treatment with *Trichoderma viride* (4 g/kg seed).",
            "Advisory: Contact your local agricultural extension service for soil amendment and micronutrient recommendations."
        ]
    }
}


def get_recommendations_for_prediction(crop: str, disease: str, health_status: str) -> dict:
    """
    Returns structured symptoms, causes, preventive measures, and next steps
    for a given crop, disease, and health status.
    """
    if health_status == "Healthy":
        return {
            "symptoms": [
                "Leaf exhibits vibrant, uniform green coloration without necrotic lesions.",
                "Healthy venation and normal leaf morphology.",
                "Absence of fungal pustules, chlorotic halos, or viral mosaic mottling."
            ],
            "causes": "Plant exhibits normal physiological development and vigorous canopy growth.",
            "preventive_measures": [
                "Continue balanced crop nutrition based on soil test recommendations.",
                "Maintain optimal irrigation schedules to prevent drought or waterlogging stress.",
                "Conduct routine weekly field scouting to catch early pest or pathogen arrivals.",
                "Keep field perimeter free of volunteer weeds that act as alternate hosts."
            ],
            "management_practices": [
                "Ensure proper crop canopy spacing and light penetration.",
                "Maintain good soil drainage and healthy root respiration.",
                "Preserve beneficial insects (predatory mites, ladybird beetles, lacewings)."
            ],
            "next_steps": [
                "No immediate chemical or curative intervention required.",
                "Continue monitoring field every 5 to 7 days.",
                "Log this scan in your history to maintain seasonal health tracking records."
            ]
        }

    if health_status == "Uncertain":
        return {
            "symptoms": [
                "Visual features could not be matched with high confidence to known disease patterns.",
                "Image may have irregular lighting, shadow obscuration, or atypical background elements.",
                "Symptoms may represent non-pathogenic abiotic stress (sunscald, nutrient imbalance, wind burn)."
            ],
            "causes": "Low model confidence (< 60%) or unfamiliar crop/symptom pattern.",
            "preventive_measures": [
                "Take another scan in bright, indirect, natural daytime lighting.",
                "Position the device 15-25 cm from a single symptomatic leaf against a clean neutral background.",
                "Check whether the crop species is supported in the system catalog."
            ],
            "management_practices": [
                "Avoid applying broad-spectrum pesticides without confirmed diagnostic identification.",
                "Examine both upper and lower leaf surfaces for microscopic pests or mite webs.",
                "Collect 2-3 fresh leaf samples in a clean paper bag for expert in-person evaluation."
            ],
            "next_steps": [
                "Retake scan with closer focus on the affected leaf area.",
                "Consult your nearest Krishi Vigyan Kendra (KVK) or district agricultural extension desk for certified lab diagnosis."
            ]
        }

    # Diseased lookup
    # Normalize crop and disease matching
    matched_entry = None
    for (k_crop, k_dis), entry in DISEASE_KNOWLEDGE_BASE.items():
        if k_crop.lower() in crop.lower() or crop.lower() in k_crop.lower():
            if k_dis.lower() in disease.lower() or disease.lower() in k_dis.lower():
                matched_entry = entry
                break

    if matched_entry:
        return {
            "symptoms": matched_entry["symptoms"],
            "causes": matched_entry["causes"],
            "preventive_measures": matched_entry["preventive_measures"],
            "management_practices": matched_entry["management_practices"],
            "next_steps": [
                "Isolate or prune visibly infected lower foliage to reduce inoculum spread.",
                "Avoid overhead sprinkler irrigation; keep the canopy dry.",
                "Consult local extension officer / Krishi Vigyan Kendra for approved bio-control formulations."
            ]
        }

    # Default general plant pathology guidance
    return {
        "symptoms": [
            f"Observed leaf discoloration and structural abnormalities consistent with {disease}.",
            "Visible symptomatic changes affecting foliar photosynthetic efficiency."
        ],
        "causes": f"Suspected plant pathogen affecting {crop}.",
        "preventive_measures": [
            "Use certified disease-resistant seeds and clean planting materials.",
            "Implement multi-season crop rotation away from the host plant family.",
            "Maintain optimal spacing for good canopy airflow and sanitation."
        ],
        "management_practices": [
            "Prune infected plant portions with sterilized shears; avoid spreading debris.",
            "Avoid handling plants during wet mornings to prevent bacterial/fungal transfer.",
            "Apply registered bio-protectants (e.g., Trichoderma or Neem-based extracts) as preventive drench."
        ],
        "next_steps": [
            "Consult your local agricultural extension service or university helpline with sample photos for localized chemical or biological treatment advisory."
        ]
    }

