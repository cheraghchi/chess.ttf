# Chess

[**Try Chess.ttf in your browser**](https://mahdi.ch/chess.ttf/) · Type `\chess` to see the starting board.

[![Chess.ttf renders the Italian Game from typed moves](chess-social-card.png)](https://mahdi.ch/chess.ttf/)

[Get Chess.ttf](Chess.ttf) · Version 1.352 · Created by **Mahdi Cheraghchi** · [SIL Open Font License 1.1](OFL.txt)

**`Chess.ttf` is a chess engine inside a single TrueType font.** Its OpenType rules validate moves, handle castling, en passant, and promotion, detect check and checkmate, and draw the board and score with an evaluation bar and ranked move hints. Draw support includes stalemate, recognized dead positions, and move-count and repetition draws. Play against the font, load a custom position, solve an in-font puzzle, or compare two continuations in the same line. A compatible editor applies the rules through normal text shaping.

Chess was created by Mahdi Cheraghchi using generative AI tools.

The editor keeps the original move text editable and syncs that text during shared play. Each player's copy of the font works out the position and draws the game locally. Outside a game line, Chess works as a regular Inter-based sans serif.

[Quick start](#quick-start) · [Commands and notation](#commands-and-notation) · [Play against the font](#play-against-the-font) · [Evaluation bar](#evaluation-bar) · [Legal move queries](#legal-move-queries) · [Draws](#draws) · [Custom positions and puzzles](#custom-positions-puzzles-and-comparisons) · [Flip the board](#flip-the-board) · [Play with two people](#play-with-two-people) · [Install by platform](#install-by-platform) · [App settings](#app-settings) · [Browser preview](#browser-preview) · [Troubleshooting](#troubleshooting) · [How it works](#how-it-works) · [Build from source](#build-from-source)

## Quick start

1. Install [Chess.ttf](Chess.ttf) or load it in a [browser preview](#browser-preview). Choose **Chess Regular** in an editor that lets you select fonts.
2. Start at about **96 pt** in a wide text field. Type `\chess` with one ordinary backslash. The starting position should appear as soon as the keyword is complete.
3. Add a space and type `e4`. Finish the move with `;` to play it. Add `e5;` for Black. You can also paste this whole line to try a four-ply example.

   ```text
   \chess;e4;e5;Nf3;Nc6;
   ```

4. Keep the game in **one unwrapped line, in one font and one character style**. Use a larger size or a wider field for the two-board views. A landscape page, narrow margins, or an editor with horizontal scrolling can help. Use the sample above to check both the board and the score before starting a long game.

The board opens as soon as the keyword is complete. Separate it from the first move with a space or semicolon. A space or semicolon after a move plays it, including the final move. Semicolons are the most reliable choice in WebKit, where spaces in move text can shift the score away from the board.

## Commands and notation

Type or paste moves with the same command. Numbers are optional and can appear on some moves or throughout the score.

| View | With evaluation and hints | Without evaluation or hints |
| --- | --- | --- |
| White at the bottom by default | `\chess` | `\no-eval-chess` |
| Reverse the single-board view | `\flip-chess` | `\no-eval-flip-chess` |
| Both boards with a shared score on the right | `\both-chess` | `\no-eval-both-chess` |
| Both boards with each bottom player's moves beside their board | `\split-chess` | `\no-eval-split-chess` |
| Both boards with the shared two-column score in the middle | `\center-chess` | `\no-eval-center-chess` |

Each two-board game view shows the same position twice, with White at the bottom on the left and Black at the bottom on the right.

### Play against the font

| Your side | Without an evaluation bar | With an evaluation bar | First turn |
| --- | --- | --- | --- |
| White | `\solo` | `\eval-solo` | Enter White’s first move. |
| Black | `\flip-solo` | `\eval-flip-solo` | Enter White’s opening move and your Black reply. The board shows Black at the bottom. |

Enter moves in algebraic notation and finish each with a space or semicolon. When playing White, try `\solo;e4;` to see Black’s first reply. When playing Black, try `\flip-solo;e4;e5;`. The font plays White’s second move. Continue by typing your own moves. After each legal move by your side, the font adds its reply to the score. Start with `\eval-solo;e4;` or `\eval-flip-solo;e4;e5;` to see the evaluation bar during the game.

The font searches legal replies starting near the center and ranks the candidates it finds by material, exposed pieces, and development. Solo replies and manually requested suggestions can differ. The opponent can castle, promotes to a queen, and checks en passant when it has no other legal move. The same input in the same release gives the same game. Edit an earlier move to replay the line with new replies. Keep the solo keyword when you copy your game text so the font can replay both sides. Play stops at checkmate, stalemate, a recognized terminal draw, or the move limit. The score counts both sides toward that limit.

Use a manual-play command such as `\chess` for repetition draws. Solo tracks the move-count rule, stalemate, and recognized dead positions.

### Play without assistance

For games where people choose both sides’ moves, use the `no-eval-` prefix after the backslash to hide the engine’s evaluation bar and both move queries. The font still validates moves, shows check and checkmate, and keeps the score and last-move highlights.

Try `\no-eval-chess;e4;d5;exd5;`. For two players sharing a document, start with `\no-eval-both-chess` so each player has their own orientation without engine assistance.

Earlier compact Chess keywords and the old unassisted aliases, such as `\solochess`, still work. To reopen a score saved with an earlier PGN keyword, replace it with the Chess command for the same view and finish the last move with a space or semicolon.

### Enter and edit moves

- Use standard algebraic notation such as `e4`, `Nf3`, `exd5`, `Nbd2`, `O-O`, and `O-O-O`. Letter case is flexible. A pending move stays visible after the board and the score marks the next entry. Add a separator to commit the move.
- If the board says **Add origin**, give more information, such as `Nbd2` or `Nb1d2`. In a position where `bxc4` is ambiguous after case folding, `Bf1xc4` specifies a bishop from f1 and `Pbxc4` specifies the b-file pawn.
- An illegal move leaves the pieces where they were. Edit the last move and commit it again. If Backspace removes a commit separator, that move becomes pending and the board goes back one position. For precise edits, copy the line into a plain-text view or temporarily use a different font while editing.
- The board highlights the starting and ending squares of the last played move. For castling, those are the king’s two squares. The highlight follows the position as you edit the game and remains visible while you type or correct the next move.
- Enter en passant as an ordinary pawn capture, such as `exd6`. Try `\chess;e4;a6;e5;d5;exd6;`. White’s pawn moves from e5 to d6 and the pawn on d5 disappears. The capture is available only on the immediate reply to that pawn’s double advance, and it must leave the capturing king safe.
- When a pawn reaches the far rank, add `=Q`, `=R`, `=B`, or `=N` to choose its new piece. For example, `g8=N` promotes to a knight, and `gxh8=Q` captures and promotes to a queen. The score computes check and mate markers from the actual position. After any number of promotions, use the usual SAN file, rank, or square when pieces of the same type can reach the same destination.
- The score can hold **150 full moves** (300 individual turns, or plies). It shows the current page of the move list. To review an earlier position, copy the source line and trim the copy after the move you want.

### Evaluation bar

The bar combines material and central occupation. A pawn is worth 1, a knight or bishop 3, a rook 5, and a queen 9. A pawn on d4, e4, d5, or e5 earns another 0.25, as does a knight or bishop in the central sixteen squares from c3 to f6. The bar fills at an eight-point lead and the label shows the full score. Checkmate fills the winner’s side, and a draw centers the bar.

Try `\chess;e4;d5;exd5;`. White is a pawn ahead and has a pawn in the center, so the bar reads **Eval +1.25 White**. Append `Qxd5;` to bring it back to even.

### Legal move queries

| Try | What the font displays |
| --- | --- |
| `\chess;?` | Up to eight ranked opening suggestions in algebraic notation. |
| `\chess;e4;e5;Nf3;?` | Ranked suggestions for Black in the current position. |
| `\chess;?g1` | All ordinary legal destinations for the selected knight, `f3` and `h3`. |

Put the shortlist’s `?` at the end of the line, after the last move separator. At the opening, you can also type `\chess?` directly. Read the results from left to right across each row. The font considers up to 24 candidates, with separate slots for checking moves and en passant captures. It puts verified mates in one first. For other moves it favors safe destinations and profitable captures, uses attacked squares to estimate recapture risk, and rewards central development when material is even. The search is bounded to those candidates and the immediate reply. Both queries include legal en passant captures and promotions. The shortlist spells out a promotion such as `g8=N` or `gxh8=Q+`. The shortlist can evaluate up to three promotion destinations, with four piece choices each. A square query shows the legal destination and you choose the promotion piece when entering the move. The shortlist can show castling as `O-O` or `O-O-O`. A king query includes legal castling destinations.

The display includes `x` for captures and enough of the origin square to identify the piece when two legal moves share a destination, as in `Ngf3` or `N3d2`. In the rare position where Chess can read `bxc4` as either a bishop or pawn capture, it shows an explicit pawn `P` or a bishop origin. The shortlist marks check with `+` and a verified mate with `#`. Try `\chess;f3;e5;g4;?` to see Black’s `Qh4#` at the top.

To play a listed move, keep the `?` and type the move followed by `;`. For example, start with `\chess;?` and append `Nf3;`. Adding one space before the move, as in `\chess;? Nf3;`, keeps the shortlist visible while you type. In WebKit, use the compact form `\chess;?Nf3;` to keep the score aligned. The question mark stays in the editable game text. You can continue with ordinary moves or open another shortlist. For example, `\chess;?Nf3;d5;?` shows the choices for White after Black plays `d5`.

To close a query without playing, delete it. Copying the display in a text editor copies the underlying game text. The move labels exist as glyphs produced by the font.

### Paste a game

Paste the algebraic **move text** onto one line after a Chess command. The semicolon at the end of this example plays the final move.

```text
\chess;1.e4;e5;2.Nf3;Nc6;
```

Move numbers, `1...` for Black, check and mate signs, `!?`, numeric annotations such as `$1`, and common result markers such as `1-0` are accepted. Leave out PGN headers, brace comments, variations, and line breaks.

A game usually begins from the standard starting position. The font validates ordinary moves, castling on either side, en passant, and every promotion choice. It writes `+` for check and `#` for checkmate in the score, using the position to determine the suffix. When checkmate ends the game, the font displays the winner. If extra moves appear after checkmate in a pasted line, trim them to show the final result. A resignation or agreed draw can be recorded beside the game line. A pasted result marker leaves the score and board at their last played position. The 136-move 2021 championship game between Magnus Carlsen and Ian Nepomniachtchi is a tested example. [Lichess Game 6](https://lichess.org/broadcast/world-chess-championship-2021/game-6/h7a3P5YF) · [FIDE game report](https://www.fide.com/fide-world-championship-2021-are-we-there-yet/)

## Draws

- **Stalemate.** The side to move has no legal move and its king is safe.
- **Dead position.** The font recognizes bare kings, a single bishop or knight against a king, positions with only kings and bishops confined to the same square color, and certain fully locked pawn formations that keep the kings on opposite sides.
- **50 and 75 moves.** After 50 moves by each side without a pawn move or capture, the font shows that a draw can be claimed. At 75 it ends the game automatically. Checkmate on the last move takes precedence. Any pawn move or capture restarts the count.
- **Repetition.** The font compares eligible positions up to eight half-moves apart, even when the intervening moves differ. It checks the pieces, side to move, castling rights, and whether an en passant capture is legal. A chain of three verified occurrences allows a claim, and a chain of five ends the game. Repetitions with a gap of more than eight half-moves and unusual dead positions may need manual adjudication. [FIDE Laws of Chess, articles 5 and 9](https://handbook.fide.com/chapter/e012023)

Append `claim;` to claim an eligible threefold or 50-move draw. For either rule you can announce a qualifying legal move with `claim <SAN>;`. If the claim succeeds, the game ends at the current position and the announced move is left out of the score. Try `\chess;Nf3;Nf6;Ng1;Ng8;Nf3;Nf6;Ng1;Ng8;` to see a threefold claim. Repeat the four moves twice more to see an automatic draw.

Try an announced 50-move claim from a position with a halfmove clock of 99. In this example the announced castle is legal, so the draw takes effect before castling.

```text
\fen r3k2r/8/8/8/8/8/8/R3K2R w KQkq - 99 51;claim O-O;
```

## Custom positions, puzzles, and comparisons

Type `\fen` to see the setup prompt. Add one space and the six FEN fields, then type `;` to open the board. Continue with normal SAN. Use `\no-eval-fen` to play from the setup without the evaluation or move hints.

```text
\fen r3k2r/8/8/8/8/8/8/R3K2R w KQkq - 0 1;O-O;
```

FEN sets the active player, castling rights, en passant, and the halfmove clock. Use one space between fields. The score starts with local move numbers, and the imported position is the first one counted for repetition. The font checks the fields and board layout. Historical reachability is the responsibility of the person supplying the position.

Type `\puzzle` to open puzzle 1, or select another puzzle with `\puzzle;2;` or `\puzzle;3;`. Enter a move and a semicolon. When the first move in a multi-move puzzle is correct, the font plays the forced reply. The board stays at the current puzzle step while you edit an unfinished or incorrect answer. The puzzle view hides evaluation and hints.

To compare two lines, begin with `\compare` and separate the lines with `|`. Include any shared opening moves on both sides. Use `\no-eval-compare` to view both lines without evaluation or hints.

```text
\compare;e4;e5;Nf3; | e4;e5;d4;
```

For two move shortlists after play has begun, use the spaced form `\compare;e4;? | d4;?`. In HarfBuzz, the tightly typed form can omit shortlist rows and evaluation bars.

## Flip the board

There are two ways to flip a single board. Use `\flip-chess` in the text, or turn on **Flip Board** in your app's OpenType panel. The feature is also called **Stylistic Set 1** or `ss01`. The two flips cancel when both are active.

| Single-board keyword | Set 1 off | Set 1 on |
| --- | --- | --- |
| `\chess` | White at bottom | Black at bottom |
| `\flip-chess` | Black at bottom | White at bottom |

Set 1 changes the viewpoint. White still moves first and the score keeps the same White and Black columns. The three two-board layouts keep their White-left and Black-right arrangement with Set 1 on or off. If an app has no stylistic-set control, use the keyword you need.

## Play with two people

The shared document, editor, or message thread carries the moves. Each player’s copy of the font reconstructs the board from the current line. Agree on whose turn it is, have that person append one move, and wait for the edit to arrive before the other person appends a reply.

### A remote game in one Pages document

Two friends can open the same Pages document from different cities and play by typing one move at a time. With `\both-chess`, the document shows White at the bottom on the left board and Black at the bottom on the right. Both players can follow the board from their own side while keeping a single score.

1. Install the same release of Chess on both Macs. Open a Pages document in **iCloud Drive**, choose **Share → Collaborate**, and give the other player **Can make changes** access. Both players should open it in desktop Pages and run the quick-start test first.
2. Enter `\both-chess;` on one line and format the whole line in **Chess Regular**. White appends `e4;`. After seeing that move appear, Black appends `e5;`. White can then append `Nf3;`.
3. Keep the document open and take turns editing that one line. Pages syncs the text, and the font on each Mac redraws the boards from it. The same line can be reopened later to resume the game. If both players edit at once, restore the last agreed move before continuing.

Use `\split-chess` for separate move columns beside the boards or `\center-chess` for a shared score between them. [Invite collaborators in Pages](https://support.apple.com/guide/pages/tan1b320e5a8/mac) · [See edits in a shared Pages document](https://support.apple.com/guide/pages/tan6df85201f/mac)

For desktop Word, save a `.docx` in **OneDrive** or **SharePoint**, choose **Share**, and give the other player edit access. Both people should open the same file in desktop Word and confirm that Chess renders the board and score before playing. **Flip Board** applied to the game line in Word is saved as character formatting in that document, so it is shared with the other person. [Microsoft Word coauthoring](https://support.microsoft.com/en-us/word/coauthor-documents-anywhere) · [How Word stores stylistic sets](https://learn.microsoft.com/en-us/openspecs/office_standards/ms-docx/4bf1dfaa-74a2-4c3b-a1bb-e3f719c94bf8)

### One source line with a private view for each player

Keep a shared plain-text line such as `\chess;e4;e5;Nf3;`. Google Docs, a shared note, a chat thread, or a collaborative code editor can carry that text even if it shows the notation instead of the board. Each player opens a copy of the latest line in a local font-aware editor or browser preview. White can keep Set 1 off and Black can enable Set 1 locally. Black can also replace `\chess` with `\flip-chess` **in the local copy** and leave Set 1 off. Append or post the next move back to the shared source.

If an editor shares only text and lets each person choose typography in **local user settings**, the same source can render independently on both screens. For example, an existing VS Code Live Share session can carry the text while each player configures their own local font settings. Test the rendering before using it for a full game. Shared workspace settings or shared document formatting can make a change visible to both people. [Live Share coediting](https://learn.microsoft.com/en-us/visualstudio/liveshare/use/coedit-follow-focus-visual-studio-code) · [VS Code font feature controls](https://code.visualstudio.com/updates/v1_40)

## Install by platform

| Platform | Setup |
| --- | --- |
| **Windows** | Right-click `Chess.ttf` and choose **Install**, or **Install for all users** if appropriate. On Windows 11 you can check **Settings → Personalization → Fonts**. Reopen the editor and select **Chess**. [Microsoft font installation](https://support.microsoft.com/en-us/windows/experience/personalization/manage-fonts-in-windows) |
| **macOS** | Double-click `Chess.ttf` and choose **Install Font**, or open **Font Book → File → Add Fonts to Current User**. If Font Book reports a duplicate, select the current edition and remove or disable the superseded one. Reopen the editor. [Apple Font Book](https://support.apple.com/guide/font-book/install-and-validate-fonts-fntbk1000/mac) |
| **Linux** | Open the file in your desktop font viewer and install it for your user. In GNOME use **Fonts**. In KDE Plasma use **System Settings → Fonts → Font Management → Install from File** when that module is available. The Fontconfig command-line procedure is below. [GNOME Fonts](https://apps.gnome.org/app/org.gnome.font-viewer/) · [KDE Fonts](https://docs.kde.org/stable_kf6/en/plasma-workspace/kcontrol/fontinst/) |
| **iPhone / iPad** | Save `Chess.ttf` to **Files**. Import it with an app that can install local fonts, such as iFont. If the app creates a configuration profile, use **Settings → Profile Downloaded → Install** and follow the prompts for that font profile. See installed fonts under **Settings → General → Fonts**. Open a document app that lists the user font. [Apple font installation](https://support.apple.com/guide/iphone/install-and-manage-fonts-iphb2517689c/ios) · [iFont import instructions](https://www.getifont.com/) |
| **Android** | Use an editor that can import a local `.ttf` into its own font picker, or open a browser editor that loads the font as a web font. Try the quick-start line in that app. Android supports app-loaded TrueType fonts, and availability in other apps depends on how they load fonts. [Android Typeface documentation](https://developer.android.com/reference/android/graphics/Typeface#createFromFile(java.io.File)) |
| **ChromeOS** | Use the browser preview or, where your Chromebook supports the **Linux development environment**, install the font inside that environment and use a Linux editor. An installation inside Linux is for Linux apps. [Chromebook Linux setup](https://support.google.com/chromebook/answer/9145439) |

For a per-user Fontconfig install on Linux, run these commands from the folder containing `Chess.ttf`, then reopen the editor and confirm that `fc-match` reports Chess.

```sh
mkdir -p ~/.local/share/fonts
cp Chess.ttf ~/.local/share/fonts/
fc-cache -f ~/.local/share/fonts
fc-match Chess
```

[Fontconfig user-font installation](https://docs.redhat.com/en/documentation/red_hat_enterprise_linux/7/html/desktop_migration_and_administration_guide/configure-fonts)

## App settings

Start with the app's default typography. Chess uses an OpenType required-ligature feature called `rlig` to replay the game. Standard or discretionary ligature controls vary by application. Turning them on can be a useful test if an app leaves the command literal. The quick-start line is the check that matters. Keep the entire line in Chess and apply any orientation setting to the entire line. [OpenType required ligatures](https://learn.microsoft.com/en-us/typography/opentype/spec/features_pt#tag-rlig)

### Microsoft Word

**Desktop Word on Windows and macOS.** Select the whole game line and set its font to **Chess Regular**. Open the Font dialog with **Ctrl+D** on Windows or **Command+D** on Mac. On Windows you can also use **Home → Font dialog launcher**, and on Mac **Format → Font**. Open the **Advanced** tab. Keep **Scale** at **100%**, **Spacing** at **Normal**, and **Position** at **Normal**. Try **Ligatures → All** if the sample remains literal and the option is available. Choose **Stylistic sets → 1** only when you want the extra flip. Apply the settings to the game text. [Microsoft Word typography](https://support.microsoft.com/en-us/word/change-the-spaces-between-text-in-word) · [Mac Font dialog](https://support.microsoft.com/en-us/word/change-the-default-settings-for-new-documents) · [Word OpenType features](https://software.sil.org/fonts/features/)

Use **Keep Text Only** when pasting a score from a website, then reapply Chess to the full line if needed. For a two-board view, try **Layout → Orientation → Landscape**, or reduce the type size until the entire board fits the page. Keep each game in its own paragraph. [Word paste options](https://support.microsoft.com/en-us/word/control-the-formatting-when-you-paste-text)

**Optional font embedding.** Install the same version on both computers first. On Windows, the embedding option is under **File → Options → Save → Embed fonts in the file**. On Mac builds that offer it, look under **Word → Settings** or **Preferences → Save**. For a document people will keep editing, clear **Embed only the characters used**. Treat embedded replay in Word as unverified. [Microsoft embedding guide](https://support.microsoft.com/en-us/office/fonts/benefits-of-embedding-custom-fonts) · [Mac embedding path](https://learn.microsoft.com/en-us/answers/questions/5121198/font-embedding-word-for-mac)

**Word for the web and Word mobile.** Font availability and typography controls are more limited than in the desktop app. When Chess is available in the picker or embedded in a document, confirm both the board and the score with the short test. Use **Open in Desktop** or copy the game line into a local preview if the web or mobile editor shows the notation. [Word browser features](https://support.microsoft.com/en-us/word/differences-between-using-a-document-in-the-browser-and-in-word) · [Office mobile font menu](https://support.microsoft.com/en-us/office/fonts/change-the-font-in-office-apps-on-a-mobile-device)

### TextEdit and Apple Pages

- **TextEdit on Mac.** In a plain-text document, choose **Format → Make Rich Text**. Select the game line and choose **Format → Font → Show Fonts** or **Command+T**, then select **Chess Regular**. To flip a local copy, open the Fonts window action menu, choose **Typography**, and enable **Flip Board** or **Stylistic Set 1** if it appears. Save as RTF to keep formatting or keep the source line as plain text to share. [TextEdit font settings](https://support.apple.com/guide/textedit/format-with-fonts-and-styles-txte2be20f33/mac) · [macOS Fonts window](https://support.apple.com/guide/mac-help/mchlp2544/mac)
- **Pages on Mac.** Select the line, then choose **Format sidebar → Style → Font → Chess**. If needed, open **More Text Options → Ligatures** and try **Use Default** first. Use the font panel’s **Typography** control when available or use the flip keyword. [Pages typography settings](https://support.apple.com/guide/pages/ligatures-tanc87eaca89/mac)
- **Pages on iPhone or iPad.** After installing the font, select the game text and tap **Format** (the paintbrush), then **Text → Font** and look for **Chess**. Where available, use **More Text Options → Ligatures** if you need to try the app’s ligature setting. The flip keyword works without a separate typography control in hosts that pass the game test. [Pages on iPhone](https://support.apple.com/guide/pages-iphone/ligatures-tan2dabc524b/ios) · [Pages on iPad](https://support.apple.com/guide/pages-ipad/ligatures-tan2dabc524b/ipados)

### LibreOffice, text editors, and layout tools

| App | What to try |
| --- | --- |
| **LibreOffice Writer** | Select the game line and choose **Format → Character → Font → Chess**. The **Features** button on the Font tab opens OpenType controls. Choose **Flip Board** or stylistic set 1 when available. Apply one font and style to the full line. [LibreOffice OpenType controls](https://help.libreoffice.org/latest/en-US/text/shared/01/font_features.html) |
| **Windows Notepad** | In recent Notepad, use the **Settings** gear, then **Font → Family → Chess**. In classic Notepad, look under **Format → Font**. Use a large size and turn off word wrap if needed. Use the flip keyword for orientation. Test this host before relying on it for play. [Notepad font controls](https://www.elevenforum.com/t/change-font-in-notepad-app-in-windows-11.13152/) |
| **VS Code** | Try **User Settings** with `editor.fontFamily` set to `Chess`, `editor.fontLigatures` set to `true`, and `editor.wordWrap` set to `off`. Increase `editor.fontSize` and use a Plain Text tab. If the sample works and you want a private flip, set `editor.fontLigatures` to the string `'ss01' on` at the user level. Code editors can split rendering runs or assume equal character widths, so check the board, score, and text editing. [VS Code setup tips](https://code.visualstudio.com/docs/editing/getting-started/tips-and-tricks) · [Feature string syntax](https://code.visualstudio.com/updates/v1_40) |
| **JetBrains editors** | Try **Settings → Editor → Font → Chess** and **Enable ligatures**. Remove the font picker's monospace restriction if it is shown and hides Chess. Use a wide Plain Text editing area, then run the short test. [JetBrains editor font settings](https://www.jetbrains.com/help/pycharm/settings-editor-font.html) |
| **Adobe InDesign / Illustrator** | Use the Type tool to enter the entire game on one line in a wide frame or as point text. Choose **Chess Regular**. InDesign exposes stylistic sets through the **Character** panel menu under **OpenType**. Illustrator has **Window → Type → OpenType → Stylistic Sets**. Choose **Flip Board** only if you want the extra inversion. [InDesign font controls](https://helpx.adobe.com/indesign/desktop/fonts/apply-and-format-fonts.html) · [Illustrator stylistic sets](https://helpx.adobe.com/illustrator/desktop/design-with-text/special-characters-glyphs/add-stylistic-sets-to-selected-text.html) |
| **Photoshop, Affinity, Inkscape** | Use a text layer or text object with Chess, at a large size and in one style. Photoshop exposes settings through **Window → Character → panel menu → OpenType**. In Affinity use the Typography controls for the selected text. Inkscape exposes font features under **Text and Font → Variants**. Use the flip keyword when a stylistic-set control is unavailable. [Photoshop OpenType controls](https://helpx.adobe.com/photoshop/desktop/text-typography/select-manage-fonts/apply-opentype-features.html) · [Affinity typography](https://www.affinity.studio/typography-software) · [Inkscape typography](https://inkscape-manuals.readthedocs.io/en/latest/styling-text.html) |
| **Google Docs, Slides, and shared notes** | Use these to share the plain game line. Google Docs uses a font picker with available fonts and provides no general upload control for local TTFs. For a live board, copy the line into a local preview or send a rendered snapshot alongside it. [Google Docs font controls](https://support.google.com/docs/answer/1663349) · [Google Docs custom font guidance](https://support.google.com/docs/thread/458431260/upload-a-new-font?hl=en) |

Other editors follow the same test. Find their font setting, select Chess for the whole line, disable wrapping if offered, and try `\chess;e4;` before trusting a long game. If the game remains literal, copy the source into a host that passes the test.

### Verification

The current font was checked in HarfBuzz, macOS Core Text and AppKit, and browser editing in Chromium, Firefox, and WebKit. Tests included ambiguous captures, checking moves, and queries after the 300th half-move. Prior releases were tested in Alpine Linux and iPhone and iPad simulators. The app menus above are documented setup paths. Chess play in Word, LibreOffice, Pages, Adobe apps, Android, ChromeOS, and shared editors is unverified with this release. Try the short board-and-score test in your setup.

## Browser preview

Open the [live tester](https://mahdi.ch/chess.ttf/) or open [index.html](index.html) locally to use it offline. Choose **Chess game** beside **Game text** or type `\chess` in the empty box to draw the starting position. The page embeds the release font and loads it for the preview. Its JavaScript updates the editable preview. Solo replies, move validation, puzzles, and board rendering run in the font. The Italian Game shows ranked suggestions. Under **More examples**, start a solo game as either color, try en passant, or start an unassisted game. Other examples include an evaluation swing, opposite-side castling, double check, checkmate, illegal and ambiguous moves, a full championship game, and ordinary text. Choose **FEN position**, **Play a puzzle**, or **Compare lines** beside **Game text** for the interactive examples. Use **Layout** to switch among the five regular board views and **Monochrome fallback** to preview the font’s regular outlines with the color layers disabled. **Fit** uses the same pixel-aligned board size in both previews. On narrow screens the preview can scroll to keep the pieces readable. **Copy text** copies the editable game line so you can share it or open it in another editor.

### Host the tester on GitHub Pages

Put the contents of the release folder in your repository, with `index.html` and `.nojekyll` at its root. In **Settings → Pages**, choose **Deploy from a branch**, select your branch and **/(root)**, then save. Share the published Pages URL. The tester loads its font from the page itself, so visitors can start playing as soon as it opens. [GitHub Pages setup](https://docs.github.com/en/pages/getting-started-with-github-pages/configuring-a-publishing-source-for-your-github-pages-site)

## Troubleshooting

| Symptom | Check |
| --- | --- |
| The backslash command is visible | Confirm you selected **Chess Regular**, use one ordinary `\`, and try the complete current keyword `\chess`. Check for older installed copies and reopen the app after installing. Try the default font settings, then the app's ligature control if one is offered. |
| Only part of the game renders | Keep everything in one same-style line. Paste as plain text, remove hard line breaks and markup, and make the line wider or the font size smaller. Avoid mixing font settings between the keyword and the moves. |
| The position updates but the score is displaced | In the tested WebKit browser setup, use semicolons instead of spaces between move tokens. Use an unwrapped view or another tested renderer. |
| The board flipped twice | Check the keyword and **Flip Board** together. With `\flip-chess`, leave Set 1 off for Black at the bottom. |
| An unplayed move is visible | Complete its notation and add the next separator. If an earlier move is illegal or ambiguous, correct that move first. |
| A command activates before adjacent non-Latin text | Some editors split scripts into separate shaping runs. A bare keyword can count as complete at that boundary. Use a code font or a separate text style when quoting the literal command. |
| The board is tiny, clipped, or monochrome | Increase the size, leave enough line height, and give the board enough horizontal room. Some renderers display the built-in monochrome vector outlines. |
| The recipient only sees move text | Send the raw game line and the same release of Chess.ttf for editing. A screenshot or a PDF exported from a working viewer provides a fixed visual copy. |

## How it works

OpenType substitutions turn the keyword and successive move tokens into a glyph sequence that represents the position. The engine scores the occupied squares, tests candidate moves for immediate checkmate, and ranks the other suggestions using recapture risk and development. Positioning places the score and query labels. COLR/CPAL layers color the scalable board and pieces, and regular TrueType outlines provide a monochrome version. A program that can load fonts still needs to shape the whole game run for the chess behavior to work.

The file [Chess.ttf](Chess.ttf) is the only Chess component needed in a compatible editor.

## Build from source

From the source directory, use Python 3 with FontTools, skia-pathops, and uharfbuzz. The Inter 4.1 source font is included under `reference/`.

```sh
python -m pip install fonttools skia-pathops uharfbuzz
python -c 'from build_board import main; main(0, san_turns=300, history=True, output="Chess.ttf")'
```

## License and credits

Mahdi Cheraghchi created Chess. Its regular alphabet and in-game lettering use outlines from Inter 4.1 by The Inter Project Authors. The font and Chess-specific build sources are distributed under the SIL Open Font License 1.1. The compiled font carries both copyright notices, the Inter trademark notice, and the full license. [License](OFL.txt) · [Font log](FONTLOG.txt) · [Inter source and license](reference/SOURCES.md)
