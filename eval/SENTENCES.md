# Sentence reading test

Made by `npm run eval:sentences` on 27 December 2026. It is overwritten each run.

**Verified: 0 of 60 sentences.** Only verified sentences count in the final numbers.

## Final numbers (verified sentences)

No sentence is verified yet, so there are no final numbers.

## Draft numbers (all sentences, verified or not)

For finding mistakes. Do not quote them.

| Field | English | Hindi | Telugu | All |
|---|--:|--:|--:|--:|
| occupation | 14/20 (70%) | 13/20 (65%) | 12/20 (60%) | 39/60 (65%) |
| age | 11/20 (55%) | 11/20 (55%) | 10/20 (50%) | 32/60 (53%) |
| state | 13/20 (65%) | 6/20 (30%) | 19/20 (95%) | 38/60 (63%) |
| gender | 16/20 (80%) | 8/20 (40%) | 14/20 (70%) | 38/60 (63%) |

Only the sentences that state the field:

| Field | English | Hindi | Telugu | All |
|---|--:|--:|--:|--:|
| occupation | 8/14 (57%) | 7/13 (54%) | 6/14 (43%) | 21/41 (51%) |
| age | 4/13 (31%) | 2/11 (18%) | 2/12 (17%) | 8/36 (22%) |
| state | 9/16 (56%) | 2/16 (12%) | 15/16 (94%) | 26/48 (54%) |
| gender | 6/10 (60%) | 3/15 (20%) | 2/8 (25%) | 11/33 (33%) |

## Mistakes

- s02 (English) “Namaste, I sell vegetables on a pushcart near the bus stand in Vijayawada, age forty two.”: age: expected 42, got nothing
- s03 (English) “My father is a 62 year old farmer but I'm just a college student, I'm twenty and a girl.”: occupation: expected student, got farmer; age: expected 20, got nothing
- s06 (English) “I'm a widow, sixty five years old, staying in a small village near Guntur.”: age: expected 65, got nothing
- s07 (English) “My husband passed away last year. I stitch blouses at home in Mysuru to run the house.”: state: expected KA, got nothing
- s08 (English) “We're from Patna, I make clay pots like my grandfather did. Man, forty eight.”: occupation: expected artisan, got nothing; age: expected 48, got nothing; state: expected BR, got nothing; gender: expected man, got nothing
- s09 (English) “Been selling chai on the roadside near Nagpur station for twenty years now.”: occupation: expected vendor, got nothing; state: expected MH, got nothing
- s10 (English) “Myself Ramesh, male, 23, doing BTech in Karimnagar, looking for a scholarship.”: occupation: expected student, got nothing; age: expected 23, got nothing
- s11 (English) “My mother is 70 and needs help with hospital bills. I work as a security guard in Pune, I'm 40.”: occupation: expected other, got nothing; state: expected MH, got nothing
- s12 (English) “I'm seventy two. Nothing else to say, just tell me what I can get.”: age: expected 72, got nothing
- s13 (English) “I am a transgender person from Chennai, thirty years old, looking for any help from government.”: age: expected 30, got nothing; state: expected TN, got nothing
- s14 (English) “Our daughter is five and I want to save for her. I'm her dad, a carpenter in Jaipur.”: state: expected RJ, got nothing; gender: expected man, got nothing
- s15 (English) “We don't own any land, we do daily wage work on other people's fields near Kurnool.”: occupation: expected other, got nothing
- s16 (English) “Me and my wife farm on leased land in Khammam district. I'm fifty five.”: age: expected 55, got nothing; gender: expected man, got nothing
- s18 (English) “I'm pregnant with my first baby, we stay in Lucknow.”: state: expected UP, got nothing
- s19 (English) “I'm from Kerala. Not looking for any loan, only want to know about pension. I am sixty one.”: age: expected 61, got nothing
- s20 (English) “Small farmer here, Anantapur side, around 45 years, gents.”: gender: expected man, got nothing
- s21 (Hindi) “मैं तेलंगाना से हूँ, खेती करता हूँ, उम्र पैंतीस साल, दो एकड़ ज़मीन मेरे नाम पर है।”: age: expected 35, got nothing; gender: expected man, got nothing
- s22 (Hindi) “लखनऊ में ठेले पर सब्ज़ी बेचती हूँ जी, उम्र चालीस साल है।”: age: expected 40, got nothing; state: expected UP, got nothing; gender: expected woman, got nothing
- s23 (Hindi) “पापा किसान हैं, पर मैं पटना के कॉलेज में पढ़ता हूँ, उन्नीस साल का हूँ।”: occupation: expected student, got farmer; age: expected 19, got nothing; state: expected BR, got nothing; gender: expected man, got nothing
- s24 (Hindi) “मैं किसान नहीं हूँ, इंदौर में ऑटो चलाता हूँ।”: state: expected MP, got nothing; gender: expected man, got nothing
- s26 (Hindi) “पति गुज़र गए हैं, मेरी उम्र बावन साल है, जयपुर के पास एक गाँव में रहती हूँ।”: age: expected 52, got nothing; state: expected RJ, got nothing
- s27 (Hindi) “बढ़ई का काम करता हूँ, भोपाल से, उम्र अट्ठाईस।”: age: expected 28, got nothing; state: expected MP, got nothing; gender: expected man, got nothing
- s28 (Hindi) “हमारा मिट्टी के बर्तन बनाने का काम है, मेरी उमर बासठ साल है।”: occupation: expected artisan, got nothing; age: expected 62, got nothing
- s29 (Hindi) “दुकान-वुकान नहीं है, कानपुर में सड़क किनारे चाय का ठेला लगाता हूँ।”: state: expected UP, got nothing; gender: expected man, got nothing
- s30 (Hindi) “बेटी दस साल की है, मैं नागपुर में लोगों के घरों में झाड़ू-पोंछा करती हूँ।”: occupation: expected other, got nothing; state: expected MH, got nothing; gender: expected woman, got nothing
- s31 (Hindi) “मैं पेट से हूँ, गया ज़िले के एक गाँव में रहती हूँ।”: state: expected BR, got nothing; gender: expected woman, got nothing
- s33 (Hindi) “मैं ट्रांसजेंडर हूँ, दिल्ली में रहती हूँ, उम्र पच्चीस।”: age: expected 25, got nothing
- s34 (Hindi) “भैया, रांची से हूँ, अभी बारहवीं में पढ़ रहा हूँ।”: occupation: expected student, got nothing; state: expected JH, got nothing; gender: expected man, got nothing
- s35 (Hindi) “पानीपत में अपनी तीन एकड़ ज़मीन है, गेहूँ-धान उगाते हैं, उम्र पचपन।”: occupation: expected farmer, got nothing; age: expected 55, got nothing; state: expected HR, got nothing
- s36 (Hindi) “वाराणसी से हूँ, बटाई की ज़मीन पर खेती करती हूँ, 38 साल की हूँ।”: state: expected UP, got nothing; gender: expected woman, got nothing
- s38 (Hindi) “कोटा में दूसरों के खेतों में मज़दूरी का काम है मेरा, उम्र 44 साल।”: occupation: expected other, got nothing; state: expected RJ, got nothing
- s39 (Hindi) “पैंसठ का हो गया हूँ बेटा, अब खेती नहीं होती, सूरत में लड़के के पास रहता हूँ।”: occupation: expected nothing, got other; age: expected 65, got nothing; state: expected GJ, got nothing; gender: expected man, got nothing
- s40 (Hindi) “गोरखपुर से बोल रही हूँ, मुझे कौन सी योजना मिल सकती है?”: state: expected UP, got nothing; gender: expected woman, got nothing
- s42 (Telugu) “గుంటూరులో రోడ్డు పక్కన కూరగాయలు అమ్ముతాను, నా వయసు నలభై రెండు.”: age: expected 42, got nothing
- s43 (Telugu) “మా నాన్న రైతు, నేనైతే డిగ్రీ చదువుతున్న అమ్మాయిని, ఇరవై ఏళ్లు.”: occupation: expected student, got farmer; age: expected 20, got nothing; gender: expected woman, got nothing
- s44 (Telugu) “నేను రైతును కాదండీ, హైదరాబాద్‌లో ఆటో నడుపుతాను.”: occupation: expected other, got farmer
- s46 (Telugu) “మా ఆయన చనిపోయారు, నాకు అరవై ఐదేళ్లు, తిరుపతి దగ్గర పల్లెటూళ్లో ఉంటాను.”: age: expected 65, got nothing; gender: expected woman, got nothing
- s48 (Telugu) “విజయవాడ బస్టాండ్ దగ్గర ఇరవై ఏళ్లుగా టీ బండి పెట్టుకుని బతుకుతున్నాను.”: occupation: expected vendor, got nothing
- s49 (Telugu) “నేను ఖమ్మంలో బీటెక్ చదువుతున్న అబ్బాయిని, వయసు ఇరవై మూడు.”: occupation: expected student, got nothing; age: expected 23, got nothing; gender: expected man, got nothing
- s50 (Telugu) “మా అమ్మకు డెబ్బై ఏళ్లు, ఆమెకు పెన్షన్ వస్తుందా? నేను నెల్లూరులో సెక్యూరిటీ గార్డుగా పని చేస్తున్నాను.”: occupation: expected other, got nothing
- s51 (Telugu) “నాకు డెబ్బై రెండేళ్లు. ఇంకేం చెప్పాలి?”: age: expected 72, got nothing
- s52 (Telugu) “నేను ట్రాన్స్‌జెండర్‌ని, విశాఖపట్నంలో ఉంటాను, నాకు ముప్పై ఏళ్లు.”: age: expected 30, got nothing
- s53 (Telugu) “మా పాపకు ఐదేళ్లు, పాప కోసం డబ్బు దాచాలి. నేను పాప తల్లిని, నిజామాబాద్‌లో బట్టలు కుట్టే పని చేస్తాను.”: occupation: expected artisan, got nothing; gender: expected woman, got nothing
- s54 (Telugu) “మాకు సొంత భూమి లేదు, అనంతపురం జిల్లాలో కూలి పనులకు వెళ్తాం.”: occupation: expected other, got nothing
- s55 (Telugu) “నల్గొండ జిల్లాలో కౌలుకు భూమి తీసుకుని వ్యవసాయం చేస్తున్నాను, మా ఆవిడ కూడా సాయం చేస్తుంది, నాకు యాభై ఐదేళ్లు.”: age: expected 55, got nothing; gender: expected man, got nothing
- s57 (Telugu) “నాకు ఇది మొదటి కాన్పు, ఇప్పుడు ఆరో నెల. మాది మహబూబ్‌నగర్.”: gender: expected woman, got nothing
- s58 (Telugu) “కర్నూలు వైపు చిన్న రైతుని, సుమారు నలభై ఐదేళ్లు ఉంటాయి.”: age: expected 45, got nothing
- s59 (Telugu) “నేను వితంతువును, నాకు నలభై ఏళ్లు, సిరిసిల్లలో చేనేత పని చేస్తాను.”: occupation: expected artisan, got nothing; age: expected 40, got nothing; state: expected TS, got nothing
- s60 (Telugu) “పెన్షన్ గురించి అడగాలి. నా వయసు అరవై ఒకటి, మా ఊరు రాజమండ్రి.”: age: expected 61, got nothing
