from macro_briefing import MacroBriefingPipeline

pipeline = MacroBriefingPipeline()
print("Using model:", pipeline.model)

# # Overnight (broader capture, stronger sources)
# report = pipeline.generate(
#     query="Overnight global macro + markets recap",
#     findings_markdown="",
#     window_mode="overnight",
#     per_section_min=8,
#     total_min_bullets=30,
# )
# print(report)

# For weekly:
report = pipeline.generate(
    query="Past week global macro + markets recap",
    findings_markdown="",
    window_mode="week",
    per_section_min=8,
    total_min_bullets=30,
)
print(report)
