# Error analysis: DRAFT by Claude (run A, spider_main_flashlite)

Status: a first-pass sort of the 25 questions that failed at least once. Check every row against the data yourself, change what you disagree with, and write your final version in `docs/error_analysis.md` in your own words. Rules for the final file: ids, categories and your notes only; never paste Spider question or SQL text.

Taxonomy: the plan's categories (wrong table or column; wrong join; wrong aggregation or GROUP BY; value or format mismatch; ambiguous question; dialect issue; hallucinated column or table; other), plus one proposed extra: "gold artifact" (the reference SQL is arguably wrong or very literal). Say in the README that this category was added during the analysis.

## Excluded from the primary number (gold result is empty): 4 ids
SP0225, SP0233, SP0234, SP0786. They appear in the viewer but not in the 140-question primary score. (SP0786's gold likely compares lowercase literals against stored capitalised values; SP0233 and SP0234 differ only by extra output columns.)

## The 21 failing questions in the primary set (my suggested category)
| id | failed runs | suggested category | one-line note (paraphrased; rewrite it) |
|---|---|---|---|
| SP0065 | 3/3 | gold artifact | gold returns duplicate rows; the model's set operation removes them |
| SP0095 | 3/3 | value or format (text-typed number, confirmed) | the column is text and missing values are the string 'null'; the model's cast turns 'null' into 0 so it picks a car with missing data; the gold's text sort is not a numeric minimum either: neither answer is right |
| SP0099 | 2/3 | ambiguous question | "name of the makers" fits both the short name and the full name column |
| SP0159 | 3/3 | value or format (text-typed number, confirmed) | gold sorts text, where 'null' sorts after the digits, so its 'largest' is a car with missing data; the model's numeric maximum is the sensible reading |
| SP0166 | 3/3 | value or format; also wrong column | same text-versus-number effect as SP0159 on the maximum, and the model returned a different name column than the one asked for |
| SP0167 | 1/3 | value or format (text-typed number, confirmed) | passes in two runs; fails in the run where the cast changes the minimum ('null' becomes 0) |
| SP0175 | 3/3 | ambiguous question | odd phrasing; the model read "more than 3" against the wrong thing |
| SP0214 | 3/3 | value or format | the question's capitalisation of a name differs from the stored value; equality is case-sensitive |
| SP0370 | 1/3 | ambiguous question | inner join (gold) versus left join (model); the model's reading includes documents with no paragraphs |
| SP0387 | 3/3 | gold artifact | gold compares against a lowercase literal, so every row passes; the model's filter is the sensible one |
| SP0388 | 3/3 | gold artifact | same question reworded, same cause as SP0387 |
| SP0469 | 3/3 | gold artifact or wrong GROUP BY | gold groups by first name; the model groups per player, which matches "each player" |
| SP0470 | 3/3 | gold artifact or wrong GROUP BY | same as SP0469 |
| SP0549 | 3/3 | value or format | the stored text has no space; the model copied the question's wording |
| SP0777 | 3/3 | ambiguous question | "larger than any" can mean larger than all or larger than at least one; gold uses the latter |
| SP0867 | 3/3 | other (extra column) | the model added a second column; passes the lenient comparison, fails strict |
| SP0897 | 3/3 | ambiguous question | which direction of the friendship table counts as "having friends" |
| SP0906 | 3/3 | ambiguous question | likes received versus likes given |
| SP0944 | 3/3 | gold artifact | gold join has no condition (effectively a cross join); the model joined properly |
| SP0988 | 3/3 | value or format (text versus number, confirmed) | the age column is text; same value, but gold returns it as text and the model as a number |
| SP0996 | 3/3 | ambiguous question | all possible combinations versus combinations that occur in the data |

Counts: gold artifact 6, text-typed numbers 5, value or format the model could not know 2, ambiguous 7, other 1 (SP0166 counted once, under text-typed numbers).

## What to check before you trust this sort
1. DONE (confirmed): car_1 `Horsepower` is text in all 406 rows and contains the string 'null'; dog_kennels `age` is text in all 15 rows.
2. SP0387/SP0388: count the rows of the table whose name column equals the question's value, with and without case folding.
3. SP0944: does the gold join have an ON clause?
4. SP0214 and SP0549: look at how the stored value is spelled.

## What this means for the README (suggested wording, not a result)
Of the 21 failing questions, about half look like benchmark artifacts or ambiguous wording rather than clear model errors, so the reported accuracy under plain execution matching is probably an underestimate of real ability. Do not turn this into a second headline number: it is a subjective review after the fact. Report the primary number as measured and describe this analysis separately.
