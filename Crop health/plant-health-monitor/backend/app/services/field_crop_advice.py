"""Short advice for sugarcane and cotton, taken from the guides in SOURCES. No chemical doses on purpose."""

SOURCES = {
    "sugarcane": ("NIPHM: pest management package for sugarcane", "https://niphm.gov.in/IPMPackages/Sugarcane.pdf"),
    "cotton": ("ICAR-CICR: guide to cotton pests and diseases",
               "https://cicr.org.in/wp-content/uploads/2026/08/CICR_Illustrative-guide-for-integrated-management-for-Cotton-Pests-Diseases-and-Nematodes.pdf"),
    "reddening": ("Indian Farming (ICAR): red leaf in cotton", "https://epubs.icar.org.in/index.php/IndFarm/article/view/49106"),
    "weedkiller": ("University of Tennessee: weedkiller damage in cotton",
                   "https://herbicidestewardship.tennessee.edu/diagnosing-suspected-herbicide-damage-in-cotton/"),
}
SUGARCANE_CARE = [
    "Plant only healthy setts. Throw away any sett that is red at the cut end or at the joint.",
    "Choose varieties that resist the disease.",
]
DIG_OUT = "Remove affected clumps with their roots and burn them."
NO_RATOON = "Do not take a ratoon crop from a diseased field."
BALANCED = "Do not give too much nitrogen. Give it in the recommended split doses."

# (crop, condition): (source, signs, cause, prevention, what to do)
ADVICE = {
    ("Sugarcane", "Red rot"): ("sugarcane", [
        "The top leaves dry. Later the cane loses colour and becomes hollow.",
        "Split a cane to check: the inside is red with white patches across it, and it smells sour.",
    ], "A fungus. It comes from diseased setts and soil, and spreads with rain water.", SUGARCANE_CARE, [
        DIG_OUT, "Make a bund around the affected part so that rain water does not carry the disease.",
        "Harvest the diseased crop as early as possible.", NO_RATOON, "Grow another crop there next.",
    ]),
    ("Sugarcane", "Rust"): ("sugarcane", [
        "Small, long yellowish spots on both sides of the leaf. They grow longer and turn red-brown.",
        "When it is severe, the whole leaf looks rusty and dries early.",
    ], "A fungus. Wind and rain splash spread it. It likes warm, humid weather.", SUGARCANE_CARE, [
        "Harvest the diseased crop as early as possible.", NO_RATOON,
    ]),
    ("Sugarcane", "Mosaic"): ("sugarcane", [
        "Hold a young top leaf against the light: pale and normal green patches form a pattern.",
        "The pale patches may turn red or dry.",
    ], "A virus. It comes with diseased setts, stays in the ratoon crop and can spread on the cutting knife.", SUGARCANE_CARE, [
        DIG_OUT, NO_RATOON,
    ]),
    ("Sugarcane", "Yellow leaf"): ("sugarcane", [
        "The middle vein turns yellow on the underside, first on the third to sixth leaf from the top.",
        "The yellow spreads into the leaf. It is seen most from October to March.",
    ], "A virus. Aphids carry it, and it also comes with infected setts.", SUGARCANE_CARE, [
        "Put up yellow sticky traps to catch aphids.", DIG_OUT, NO_RATOON,
    ]),
    ("Cotton", "Bacterial blight"): ("cotton", [
        "Small water-soaked spots that become brown or black, with straight edges along the veins.",
        "Look under the leaf for a shiny dried film on the spots.",
    ], "Bacteria. They live in seed and old cotton stalks, and spread with rain splash in warm, humid weather.", [
        "Use treated seed and a hybrid that resists the disease.", BALANCED, "Keep the field free of weeds so that air can move.",
    ], [
        "Remove and destroy seedlings that are infected early.", "Do not use sprinklers. Water through furrows.",
        "After the season, clear the old plants and plough deep.",
    ]),
    ("Cotton", "Leaf curl virus"): ("cotton", [
        "Small veins on the young top leaves become thick. Leaves curl up or down.",
        "Small leaf-like growths may appear under the leaf. Plants stay short.",
    ], "A virus. Whiteflies carry it. In India it is mainly a problem in Punjab, Haryana and Rajasthan, so have it checked here.", [
        "Choose a variety that resists it.", "Remove weeds in and around the field.", "Do not grow okra, tomato or gourds next to cotton.",
    ], [
        "Pull out infected plants early and bury them deep.", "Put up 8 to 10 yellow sticky traps per acre for whiteflies.", BALANCED,
    ]),
    ("Cotton", "Jassid damage"): ("cotton", [
        "Leaf edges turn yellow and curl down. Later they turn brick red or brown.",
        "Look under the leaf for small green insects between the veins.",
    ], "Small green insects called jassids suck sap from under the leaf. In central India they peak in July and August.", [
        "Choose a variety that resists jassids.", BALANCED, "Keep the field edges free of weeds.",
    ], [
        "Check 20 plants per acre, 3 leaves on each. Act when there are 2 or more young jassids per leaf on average.",
        "Put up 8 yellow sticky traps per acre.", "Avoid strong sprays early in the season. They kill the insects that eat jassids.",
    ]),
    ("Cotton", "Leaf reddening"): ("reddening", [
        "Older leaves turn yellow at the edge, then red all over. Later they dry and fall.",
    ], "Usually not a disease. Lack of nitrogen or magnesium, cold nights, and too little or too much water can cause it.", [
        "Give fertilizer by soil test, in split doses.", "Drain standing water, and do not let the soil dry out while bolls form.",
    ], [
        "Look under the leaves first. Jassids can also turn leaves red.",
        "Ask the officer whether a urea or magnesium sulphate spray at the boll stage will help.",
    ]),
    ("Cotton", "Weedkiller damage"): ("weedkiller", [
        "New leaves are long, narrow and crinkled, with veins running side by side.",
    ], "Often weedkiller such as 2,4-D that drifted from a nearby field or was left in the spray pump.", [
        "Keep a separate pump for weedkiller, or wash it very well.", "Do not spray weedkiller near cotton when there is wind.",
    ], [
        "Write down the date and the place, and take photos.", "Watch whether the new leaves come out normal.",
    ]),
    ("Cotton", "Variegation"): (None, [
        "Clear white or yellow patches on an otherwise normal leaf.",
    ], "We did not find an official guide for this. Ask the officer to look at the plant.", [], [
        "Check whether only a few plants have it, or whether it is spreading.",
    ]),
}


def advice_for(crop: str, condition: str) -> dict:
    source, signs, cause, prevention, action = ADVICE[crop, condition]
    name, url = SOURCES.get(source, (None, None))
    return {
        "symptoms": signs, "causes": cause, "preventive_measures": prevention, "management_practices": action,
        "next_steps": [], "source": {"name": name, "url": url} if url else None,
    }
