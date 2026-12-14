-- Before rpm installs or upgrades orchard's kernel: keep the modules of the kernel that
-- boots today aside, so it stays as the fallback entry (orchard docs/boot-contract.md).
-- Lua, as Fedora has its %pretrans: it runs before anything of the transaction, even a shell, is installed.
if posix.access("/usr/lib/orchard/boot-entries", "x") then
	rpm.execute("/usr/lib/orchard/boot-entries", "save")
end
