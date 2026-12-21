# make pot           Extract translatable strings from .py and .inx files.
# make update-po     Refresh the template and merge new strings into po/ru.po.
# make translations  Check and compile po/ru.po (default).

DOMAIN := cfast-inkex
POT := po/$(DOMAIN).pot
MO := locale/ru/LC_MESSAGES/$(DOMAIN).mo
INX := $(wildcard *.inx)
PY := $(wildcard cfast_*.py export_*.py)
XGETTEXT := xgettext --from-code=UTF-8 --package-name=$(DOMAIN) --no-wrap \
	--copyright-holder="cfast-inkex contributors" --msgid-bugs-address=https://github.com/bvchirkov/cfast-inkex/issues

.PHONY: pot update-po translations

translations: $(MO)

pot:
	$(XGETTEXT) --its=po/inx.its -o $(POT) $(INX)
	$(XGETTEXT) --language=Python --keyword=_ --join-existing -o $(POT) $(PY)

update-po: pot
	msgmerge --update --backup=none --no-wrap po/ru.po $(POT)

$(MO): po/ru.po
	mkdir -p $(@D)
	msgfmt --check --check-format -o $@ $<
