# Roadmap

Each item can land separately. Record failures as well as successful tests. These are engineering goals without promised release dates.

1. [First workspace search](https://github.com/ichitrang/nexOS/issues/1) — reproduce a search with sample data on a fresh checkout.
2. [Kernel provenance](https://github.com/ichitrang/nexOS/issues/2) — compare the import against a trusted revision before replacing any build input.
3. [Debian live boot](https://github.com/ichitrang/nexOS/issues/3) — capture a repeatable VM run independently of the custom kernel.
4. **Custom guest** — compile the kernel, validate required symbols, boot to login and confirm the monitor, CLI, persistent disk and rollback across restarts.
5. **Desktop and isolation** — exercise keyboard navigation, GTK launch, consent flows, real local inference and sandbox boundaries with synthetic workloads.
6. **Installer** — after live boot succeeds, install to a blank virtual disk, detach the ISO and confirm independent reboot and login.

Before wider distribution, review security, kernel maintenance, corresponding sources, notices, signing and recovery. Track evidence in [validation](NexOS/docs/VALIDATION.md).
