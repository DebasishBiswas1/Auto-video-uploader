"""The 10 niches. Each one has its own look, voice, topic ideas and accuracy rules.

theme: colors used by the animation runtime AND given to Claude so the SVG art matches.
particles: the animated background (stars, bubbles, dust, cells, sparks, rain, ash, leaves, coins, embers).
"""

NICHES = {
    "space": dict(
        name="Space & Astronomy",
        theme=dict(bg1="#05060f", bg2="#1a1446", accent="#7c9cff", accent2="#ff7ad9", text="#f2f4ff"),
        particles="stars", voice="am_michael", category="28",
        tags=["space", "astronomy", "universe", "nasa", "planets", "science facts"],
        seeds="black holes, neutron stars, planets and moons, exoplanets, the Sun, galaxies, "
              "cosmic scale, missions and telescopes, strange physics in space",
        rules="Use current accepted measurements (NASA/ESA). Say 'about' for rounded numbers. "
              "Separate confirmed findings from hypotheses.",
        disclaimer="",
    ),
    "ocean": dict(
        name="Deep Ocean",
        theme=dict(bg1="#011627", bg2="#03405e", accent="#2ee6d6", accent2="#ffd166", text="#e9fbff"),
        particles="bubbles", voice="af_heart", category="28",
        tags=["ocean", "deep sea", "marine biology", "sea creatures", "science facts"],
        seeds="deep-sea creatures, bioluminescence, trenches, pressure, whales, coral reefs, "
              "shipwrecks, ocean currents, unexplored seafloor",
        rules="Depths and sizes must match reliable sources (NOAA, scientific papers). "
              "No exaggerated 'monster' claims.",
        disclaimer="",
    ),
    "ancient": dict(
        name="Ancient Civilizations",
        theme=dict(bg1="#1a1208", bg2="#4a3214", accent="#f2b544", accent2="#d9643a", text="#fff6e5"),
        particles="dust", voice="bm_george", category="27",
        tags=["history", "ancient history", "ancient egypt", "rome", "archaeology"],
        seeds="Egypt, Rome, Greece, Mesopotamia, Indus Valley, Maya, Inca, China, inventions, "
              "lost cities, daily life, archaeology discoveries",
        rules="Give dates as approximate (c.) where historians do. Mark legends as legends. "
              "No pseudo-archaeology (aliens, Atlantis as fact).",
        disclaimer="",
    ),
    "biology": dict(
        name="Human Body",
        theme=dict(bg1="#1a0610", bg2="#4b0f2c", accent="#ff5c8a", accent2="#7ef0c0", text="#fff0f5"),
        particles="cells", voice="af_bella", category="28",
        tags=["human body", "biology", "anatomy", "health facts", "science facts"],
        seeds="brain, heart, immune system, cells, DNA, senses, sleep, digestion, bones, "
              "muscles, evolution of the body",
        rules="Educational only: never give medical advice, doses or treatment claims. "
              "Use peer-reviewed or major health-body sources.",
        disclaimer="Educational content only, not medical advice.",
    ),
    "psychology": dict(
        name="Psychology",
        theme=dict(bg1="#0d0a1f", bg2="#2d1b5e", accent="#b18cff", accent2="#5ce1ff", text="#f4efff"),
        particles="sparks", voice="am_puck", category="27",
        tags=["psychology", "human behavior", "brain", "cognitive bias", "mind"],
        seeds="cognitive biases, memory, habits, famous experiments, emotions, decision making, "
              "social psychology, motivation",
        rules="Mention when a famous study failed replication or is disputed. "
              "No diagnosis or therapy advice.",
        disclaimer="Educational content only, not professional advice.",
    ),
    "earth": dict(
        name="Earth & Weather",
        theme=dict(bg1="#06141a", bg2="#11384a", accent="#4fc3f7", accent2="#ffb74d", text="#eefaff"),
        particles="rain", voice="am_adam", category="28",
        tags=["earth science", "weather", "volcanoes", "geology", "nature facts"],
        seeds="volcanoes, earthquakes, storms, lightning, climate zones, glaciers, deserts, "
              "the atmosphere, rocks and minerals, extreme weather records",
        rules="Use measured records from official bodies (WMO, USGS, NOAA). "
              "Climate statements must match scientific consensus.",
        disclaimer="",
    ),
    "paleo": dict(
        name="Dinosaurs & Prehistoric Life",
        theme=dict(bg1="#0f1408", bg2="#2f3d12", accent="#a5d65a", accent2="#ff8f3d", text="#f6ffe8"),
        particles="leaves", voice="bm_fable", category="27",
        tags=["dinosaurs", "paleontology", "fossils", "prehistoric", "science facts"],
        seeds="dinosaurs, mass extinctions, megafauna, fossils, early life, ice age animals, "
              "flying and marine reptiles",
        rules="Say 'scientists estimate' for sizes and dates. Reflect current findings "
              "(e.g. feathered dinosaurs).",
        disclaimer="",
    ),
    "philosophy": dict(
        name="Philosophy & Stoicism",
        theme=dict(bg1="#0e0e10", bg2="#2a2a33", accent="#e8d5a8", accent2="#9fb4c7", text="#f7f5ef"),
        particles="ash", voice="bm_george", category="27",
        tags=["philosophy", "stoicism", "marcus aurelius", "wisdom", "life lessons"],
        seeds="Stoic ideas, Marcus Aurelius, Seneca, Epictetus, famous thought experiments, "
              "Socrates, practical wisdom, paradoxes",
        rules="Quotes MUST be correctly attributed and from real works (give the work). "
              "If unsure, paraphrase and say 'the idea'. No fake quotes.",
        disclaimer="",
    ),
    "finance": dict(
        name="Money & Personal Finance",
        theme=dict(bg1="#04140c", bg2="#0d3b25", accent="#3ddc84", accent2="#ffd54f", text="#effff6"),
        particles="coins", voice="am_michael", category="27",
        tags=["personal finance", "money", "investing basics", "saving", "financial literacy"],
        seeds="compound interest, inflation, history of money, budgeting rules, behavioral "
              "finance, famous market events, how banks work",
        rules="General education only: never recommend specific stocks, coins or products, "
              "no promises of returns. Use worked examples with round numbers.",
        disclaimer="Educational content only, not financial advice.",
    ),
    "mythology": dict(
        name="Mythology & Legends",
        theme=dict(bg1="#120818", bg2="#3d1748", accent="#ffb347", accent2="#c77dff", text="#fff4e8"),
        particles="embers", voice="bm_fable", category="27",
        tags=["mythology", "greek mythology", "norse mythology", "legends", "gods"],
        seeds="Greek, Norse, Egyptian, Hindu, Japanese, Celtic, Mesopotamian myths; gods, "
              "monsters, heroes, creation stories",
        rules="Present myths as stories from a culture, with respect. Name the source text or "
              "tradition. Note when versions differ.",
        disclaimer="",
    ),
}

ORDER = list(NICHES)
