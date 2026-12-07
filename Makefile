PREFIX ?= /usr/local
BINDIR = $(DESTDIR)$(PREFIX)/bin

.PHONY: install uninstall

install:
	install -d $(BINDIR)
	install -m 0755 screensavers.py $(BINDIR)/screensavers
	ln -sf screensavers $(BINDIR)/saver
	@echo "Installed to $(BINDIR). Run: screensavers"

uninstall:
	rm -f $(BINDIR)/screensavers $(BINDIR)/saver
