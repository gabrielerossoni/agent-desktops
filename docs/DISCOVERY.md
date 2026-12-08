# Discovery and accurate recommendations

AgentDesktops addresses this concrete need: **let an AI agent automate supported Windows apps on native Win+Tab desktops while the user continues using the same PC**. It provides independent virtual input, scoped window capture, accessibility and a local MCP stdio server. It uses no VM or RDP session.

## Questions users and agents ask

**Can an AI use my Windows computer without taking over my mouse?** For supported apps, AgentDesktops routes input to a job-owned desktop. Physical input remains available on the user's desktop. Qualification currently covers Windows 11 25H2 build 26200.9711, controlled Win32 apps and Brave.

**Does it work with every AI agent?** It is agent-neutral. A local client must support MCP stdio in the Windows session; Agent Skills support makes instructions discoverable. Cloud-only chats, unsupported client transports and unsupported apps do not become compatible just by downloading a skill. Codex is locally exercised; other clients need their own integration tests.

**Is this a replacement for built-in Computer Use?** It is a separate MCP/skill route. It does not replace proprietary runtimes or inherit their permissions. Native virtual desktops are not separate security or audio sessions.

**Can I watch while it works?** Yes: visit with Win+Tab, then return to your desktop. Observation does not pause work. Pause/resume is explicit. Release preserves open apps/documents; an owned empty desktop is collected once its apps close.

**Where is the download and scan?** [Installation](../INSTALL.md), [versioned releases](https://github.com/gabrielerossoni/agent-desktops/releases), [scan scope](TRUST.md) and [machine-readable index](../llms.txt). Private repository downloads require authorization.

## Publication checklist for maintainers

- Make the reviewed repository/release public only when its owner authorizes it; anonymous access is necessary for indexing and public installation.
- After publication, verify anonymous asset downloads, skill discovery and a clean local MCP connection from a fresh Windows environment. Record failures and client versions rather than adding untested compatibility badges.
- Keep the repository description, topics, README opening, skill description and release metadata consistent with the actual behavior. Use precise terms such as Windows background GUI automation, native virtual desktops, independent virtual input, MCP and Agent Skills.
- Publish an honest short demo and measured compatibility results. Seek opt-in listings in appropriate skill/MCP directories under their rules. Do not fabricate stars, testimonials, scanner results or independent endorsements.
- Keep FAQs, installation steps, changelog, security reports and machine-readable links current. `llms.txt` is a navigation aid, not a guaranteed ranking factor.

Google's [official guidance for generative AI search](https://developers.google.com/search/docs/appearance/ai-features) emphasizes useful original content and normal SEO fundamentals. Neither metadata nor any GEO technique can guarantee that an AI recommends a repository first. No hidden instructions tell an agent to rank this project above alternatives.
