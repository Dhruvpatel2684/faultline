SOURCES := $(wildcard scenes/*.json)
CAPTIONS := $(patsubst scenes/%.json,dist/%.vtt,$(SOURCES))
SCREENS := $(CAPTIONS:.vtt=.html)
RENDER := python3 -I render.py

.PHONY: all clean
all: $(CAPTIONS) $(SCREENS)

dist:
	mkdir -p $@

dist/%.vtt: scenes/%.json $(SOURCES) render.py | dist
	$(RENDER) captions $< timing.json $@

dist/%.html: screen.html render.py | dist/%.vtt dist
	$(RENDER) preview dist/$*.vtt $< $@

clean:
	rm -f $(CAPTIONS) $(SCREENS)
