import hashlib
import unittest
from collections import Counter
from pathlib import Path

from app import db
from evals import anchor

ROOT = Path(__file__).resolve().parent.parent
CORPUS = ROOT / "corpus"

# The five milestone 1 files. Chunk ids are positional and the saved milestone 1 rows name them,
# so these files never change.
FROZEN = {
    "battery-replacement": "0d5757b572ae4dcdaf9ffc6f8254f16fc0d675c5a9d8e3735ad57572768cb20e",
    "front-brake-pads": "0d1d27269e029160e04e177294204be3ff37b63272c1c3ad747315c01fb28788",
    "oil-change": "f3016cd0c653f8d9a7228c7c7ca9dc3feb9007dd4e2345d4dc715f27b407b2f4",
    "rear-brake-pads": "1f891954450cdd89500b0f6bd9620bb9086de4e33d011789055e2f6fe647f7f9",
    "shop-safety": "3504f1b80aa94141d5c2d5ee2f0eac6b8687e94e73cac04f4dbd4b0e36de4b30",
}
CHUNKS = {
    "battery-replacement": 8,
    "front-brake-pads": 10,
    "oil-change": 8,
    "rear-brake-pads": 9,
    "shop-safety": 6,
    "front-brake-pads-larch": 10,
    "oil-change-larch": 8,
    "brake-fluid-flush": 8,
    "coolant-drain-refill": 8,
    "transmission-fluid-service": 8,
    "alternator-replacement": 9,
    "engine-air-filter": 6,
    "rear-brake-shoes": 10,
    "shop-waste": 7,
    "lift-operation": 7,
    "osha-brake-clutch-asbestos": 9,
}
# Confusers that were designed in. If one of these goes, the questions built on it mean nothing.
DESIGNED = [
    ("front-brake-pads#6", "79 ft-lb"),
    ("front-brake-pads-larch#6", "129 ft-lb"),
    ("front-brake-pads-larch#6", "32 ft-lb"),
    ("front-brake-pads-larch#4", "26 mm"),
    ("front-brake-pads-larch#7", "98 ft-lb"),
    ("rear-brake-shoes#7", "98 ft-lb"),
    ("rear-brake-shoes#4", "297 mm"),
    ("oil-change-larch#3", "26 ft-lb"),
    ("oil-change-larch#4", "18 ft-lb"),
    ("oil-change-larch#5", "6.3 quarts"),
    ("transmission-fluid-service#3", "35 ft-lb"),
    ("transmission-fluid-service#4", "29 ft-lb"),
    ("transmission-fluid-service#5", "95"),
    ("transmission-fluid-service#5", "113"),
    ("brake-fluid-flush#4", "7 ft-lb"),
    ("brake-fluid-flush#4", "5 ft-lb"),
    ("alternator-replacement#2", "steps 1 and 2 of the 12-volt battery replacement"),
    ("alternator-replacement#6", "reversing steps 1 and 2"),
    ("lift-operation#5", "9,000"),
    ("lift-operation#5", "12,000"),
]


class Corpus(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.chunks = db.read_corpus(CORPUS)

    def test_the_milestone_1_files_have_not_changed(self):
        for stem, digest in FROZEN.items():
            data = (CORPUS / f"{stem}.md").read_bytes()
            self.assertEqual(hashlib.sha256(data).hexdigest(), digest, stem)

    def test_each_document_has_the_planned_number_of_chunks(self):
        self.assertEqual(dict(Counter(c["doc"] for c in self.chunks)), CHUNKS)

    def test_each_file_is_marked_synthetic_or_names_its_source(self):
        for path in sorted(CORPUS.glob("*.md")):
            text = path.read_text(encoding="utf-8")
            synthetic = "\nSYNTHETIC TEST DOCUMENT." in text
            sourced = "\nsource_url: https://" in text
            self.assertNotEqual(synthetic, sourced, path.name)

    def test_the_designed_confusers_are_in_place(self):
        bodies = {c["id"]: c["body"] for c in self.chunks}
        for chunk_id, words in DESIGNED:
            self.assertIn(words, bodies.get(chunk_id, ""), chunk_id)


SOURCES = {
    "osha-shib-072606.pdf": "e1d617cf6a591f8ea33e98ac05d503fcc47ddc2aed5560953092ff320cb25fc2",
    "osha-shib-072606.txt": "1cc1268ff4f96d1f094367ac0d698ee5e85e1c3f1b0f4966f2cd2374b16825e9",
}


class RealDocument(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source = (CORPUS / "sources" / "osha-shib-072606.txt").read_text(
            encoding="utf-8"
        )
        cls.chunks = [c for c in db.read_corpus(CORPUS) if c["doc"] == anchor.DOC]
        cls.lines = [c["section"] for c in cls.chunks]
        cls.lines += [
            line for c in cls.chunks for line in c["body"].splitlines() if line.strip()
        ]

    def test_the_stored_files_are_the_ones_that_were_checked(self):
        for name, digest in SOURCES.items():
            data = (CORPUS / "sources" / name).read_bytes()
            self.assertEqual(hashlib.sha256(data).hexdigest(), digest, name)

    def test_it_names_its_source_and_the_day_it_was_fetched(self):
        text = (CORPUS / f"{anchor.DOC}.md").read_text(encoding="utf-8")
        self.assertIn(
            "\nsource_url: https://www.osha.gov/sites/default/files/publications/SHIB072606.pdf\n",
            text,
        )
        self.assertRegex(text, r"\nretrieved: 2026-10-\d\d\n")

    def test_every_line_of_every_chunk_is_in_the_source_word_for_word(self):
        self.assertGreater(len(self.lines), 40)  # a check over no lines would pass
        self.assertEqual(anchor.missing(self.lines, self.source), [])

    def test_the_chunks_are_the_whole_body_in_order_with_nothing_left_out(self):
        chunks = "\n".join(f"{c['section']}\n{c['body']}" for c in self.chunks)
        self.assertEqual(
            anchor.squash(chunks), anchor.squash(anchor.body_text(self.source))
        )

    def test_the_check_catches_a_changed_word(self):
        changed = [
            line.replace("prohibited", "allowed")
            for line in self.lines
            if "prohibited" in line
        ]
        self.assertTrue(changed)
        self.assertEqual(anchor.missing(changed, self.source), changed)


if __name__ == "__main__":
    unittest.main()
