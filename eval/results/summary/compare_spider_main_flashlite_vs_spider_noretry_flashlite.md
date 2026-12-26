# Paired Comparison: spider_main_flashlite vs spider_noretry_flashlite

## Run Metadata
- **spider_main_flashlite:** model=`gemini-3.5-flash-lite`, max_retries=`2`, git_commit=`1f9b78f`
- **spider_noretry_flashlite:** model=`gemini-3.5-flash-lite`, max_retries=`0`, git_commit=`78c759a`
- **Questions paired (scored & non-empty in both):** 140

## Results
- **spider_main_flashlite:** strict=86.2%, lenient=86.9%
- **spider_noretry_flashlite:** strict=84.8%, lenient=85.5%
- **Difference (spider_main_flashlite - spider_noretry_flashlite, strict):** +1.43 pp (95% paired bootstrap CI: [-0.48, +3.57] pp)
- **Per-question wins:** spider_main_flashlite better=7, spider_noretry_flashlite better=2, equal=131

## Paired Question IDs
- `['SP0006', 'SP0027', 'SP0032', 'SP0044', 'SP0046', 'SP0051', 'SP0057', 'SP0061', 'SP0065', 'SP0067', 'SP0071', 'SP0073', 'SP0080', 'SP0081', 'SP0094', 'SP0095', 'SP0099', 'SP0103', 'SP0104', 'SP0127', 'SP0142', 'SP0146', 'SP0159', 'SP0163', 'SP0166', 'SP0167', 'SP0175', 'SP0178', 'SP0196', 'SP0203', 'SP0209', 'SP0214', 'SP0216', 'SP0217', 'SP0220', 'SP0269', 'SP0270', 'SP0271', 'SP0273', 'SP0274', 'SP0276', 'SP0284', 'SP0285', 'SP0296', 'SP0300', 'SP0322', 'SP0323', 'SP0332', 'SP0344', 'SP0348', 'SP0352', 'SP0363', 'SP0367', 'SP0370', 'SP0373', 'SP0379', 'SP0387', 'SP0388', 'SP0389', 'SP0405', 'SP0410', 'SP0429', 'SP0432', 'SP0438', 'SP0457', 'SP0459', 'SP0464', 'SP0469', 'SP0470', 'SP0473', 'SP0501', 'SP0511', 'SP0517', 'SP0546', 'SP0549', 'SP0551', 'SP0558', 'SP0563', 'SP0565', 'SP0570', 'SP0574', 'SP0580', 'SP0591', 'SP0597', 'SP0598', 'SP0603', 'SP0616', 'SP0618', 'SP0623', 'SP0633', 'SP0643', 'SP0650', 'SP0655', 'SP0658', 'SP0663', 'SP0665', 'SP0671', 'SP0677', 'SP0686', 'SP0699', 'SP0701', 'SP0704', 'SP0714', 'SP0718', 'SP0721', 'SP0733', 'SP0735', 'SP0746', 'SP0747', 'SP0762', 'SP0764', 'SP0777', 'SP0781', 'SP0791', 'SP0794', 'SP0824', 'SP0825', 'SP0826', 'SP0828', 'SP0841', 'SP0849', 'SP0854', 'SP0863', 'SP0864', 'SP0867', 'SP0875', 'SP0882', 'SP0887', 'SP0890', 'SP0897', 'SP0906', 'SP0944', 'SP0947', 'SP0980', 'SP0988', 'SP0996', 'SP1006', 'SP1012', 'SP1016', 'SP1020']`
