"""Convert Natural Stories tokens into the .sentitems format expected by
byungdoh/llm_surprisal's get_llm_surprisal.py.

The script joins lines within an !ARTICLE with single spaces and then does
story.split(" "), so emitting one story per line with single-space joins makes
its word list identical to our (item, zone) corpus tokens.
"""
import pandas as pd

toks = pd.read_csv("../surprisal-rt/data/all_stories.tok", sep="\t")
lines, order = [], []
for item, grp in toks.groupby("item", sort=True):
    grp = grp.sort_values("zone")
    words = [str(w) for w in grp["word"]]
    assert not any(" " in w for w in words), f"embedded space in story {item}"
    lines.append("!ARTICLE")
    lines.append(" ".join(words))
    for z, w in zip(grp["zone"], words):
        order.append({"item": item, "zone": z, "word": w})

with open("natural_stories.sentitems", "w") as f:
    f.write("\n".join(lines) + "\n")
pd.DataFrame(order).to_csv("word_order.csv", index=False)
print(f"wrote natural_stories.sentitems: {len(lines)//2} stories, {len(order)} words")
