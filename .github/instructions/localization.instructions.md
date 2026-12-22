---
applyTo: "**/*.strings,**/*.stringsdict,**/*.xcstrings,**/Views/**/*.swift,**/Features/**/*.swift,**/ShortcutsUI/**/*.swift,**/ios_common_ui/Sources/**/*.swift"
---

# Localization

The app ships in three languages: English (`en`), Spanish (`es`) and Canadian French (`fr-CA`), under
the app's `Resources/` (`en.lproj`, `es.lproj`, `fr-CA.lproj`, or a string catalog that holds all
three). An English change is not finished until the other two follow it. Shared UI text in
`ios_common_ui`, and any SDK repo that carries user-facing strings, follow the same rule in their own
resource folders.

## When this applies

Any change that adds, rewrites or removes user-facing English text: a `Localizable.strings` or
`.stringsdict` entry, a string catalog entry, a literal in a view that should have been an entry, an
alert, a toast, a notification, a Shortcuts or intent phrase, an accessibility label or an error
message shown to the user. A change that touches none of these has nothing to check.

## What to do

For every English key the change adds, edits or removes:

1. **Find the same key in `es` and `fr-CA`.** Look in every place the key is defined (the
   `.strings` files, the `.stringsdict` for plurals, or the catalog).
2. **Added key:** it must exist in all three languages, with the same key name.
3. **Removed or renamed key:** remove or rename it in all three; none keeps an orphan.
4. **Reworded English text:** `es` and `fr-CA` must say the same thing as the new English, not the
   old. A value that is still the old meaning is a miss, even if the key exists. Say which key and
   why.
5. **Placeholders match:** the same number and kind of format specifiers (`%@`, `%d`, `%1$@`, …) in
   every language. Where the word order differs, use positional specifiers (`%1$@`, `%2$@`) in all
   three. A `.stringsdict` plural rule must define every plural form that language needs, not
   just English's `one` and `other`.
6. **Same punctuation and tone rules as the existing strings** in that language (`fr-CA` spacing
   before `:`, `?` and `!` follows what the file already does). Match its style; don't introduce a new one.
7. Brand names, product names, units and the key itself stay as in English where the existing strings
   keep them.

## Who writes the translation

The developer writes the `es` and `fr-CA` values in the same task as the English change, from the
ticket and the neighbouring strings. They are a working draft: **never say they are final.** In the
workflow report, list every key whose `es` or `fr-CA` text was
written or changed by the workflow, so a translator or a native speaker can review them. If the
ticket supplies the translations, use them exactly. If the English meaning is unclear, ask the
planner's open question rather than guess.

## Review

`qatalyst-code-reviewer` checks the diff against the rules above: for each English key changed,
confirm the `es` and `fr-CA` entries are in the diff too and follow it. A missing or stale
translation is a review comment, not a note.
