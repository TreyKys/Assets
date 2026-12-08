// Research reproduction of the Bank Van Breda / Bank J. Van Breda mobile client's
// AttachmentDto, for the triager-requested PoC on report BANKVANBREDA-2DR5X96O.
// Source: BVB.EOS.OnlineBanking.UI.Mobile.Services.ApiServices.App.Contracts/AttachmentDto.cs
// Evidence snippet (committed): vm-results/03-xss-escalation-evidence/AttachmentDto.cs
//
// The original DTO is a Newtonsoft.Json code-generated class with ~13 fields; this
// reproduction keeps only the two the sink actually reads so the ported HtmlHelper
// signature matches byte-for-byte. `fileName` is a plain string with no sanitisation
// on the DTO itself — `AttachmentDto.cs:120` has only a raw get/set.

package be.research.bvbrepro

/**
 * Minimal shape of the bank's `AttachmentDto`, carrying only the two fields the
 * `GetHTMLChatAttachmentSource` sink reads. The real DTO has more fields
 * (fileExtension, fileSize, type, content, createDate, …); none of them affect
 * the sink and they are omitted to keep the reproduction legible.
 *
 * @property attachmentId the server-assigned GUID; the href carries it verbatim
 *                        as the `att#<GUID>` payload passed to `invokeCSCode`.
 *                        A `Guid` in the real code; a `String` here is fine for
 *                        the harness.
 * @property fileName     the attacker-controllable value. The real `AttachmentDto.FileName`
 *                        is populated from the OS document picker on upload
 *                        (`ShowConversationDetailUIProcess.cs:4268`,
 *                        `RegisterConversationUIProcess.cs:1041` — both commit
 *                        `FileName = text` with no transform), round-trips
 *                        through the server unmodified in every code path the
 *                        decompiled client observes, and is interpolated raw
 *                        into HTML at `HTMLHelper.cs:904`.
 */
data class AttachmentDto(
    val attachmentId: String,
    val fileName: String,
)
