import argparse
import csv
import re
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable, List, Sequence, Tuple

from pypdf import PdfReader, PdfWriter


@dataclass(frozen=True)
class SectionSpec:
	output_filename: str
	page_numbers_1_based: List[int]


def parse_pages_spec(pages_spec: str) -> List[int]:
	"""
	Parse a page spec like '12-25, 30, 33-34' into a sorted list of unique 1-based page numbers.
	Accepts spaces, tabs, and mixed commas.
	"""
	if not pages_spec or not pages_spec.strip():
		raise ValueError("Empty pages specification")

	tokens = re.split(r"[,\uFF0C]+", pages_spec)  # support normal and full-width commas
	page_set = set()
	for token in tokens:
		token = token.strip()
		if not token:
			continue
		# Range: start-end
		m = re.fullmatch(r"(\d+)\s*-\s*(\d+)", token)
		if m:
			start = int(m.group(1))
			end = int(m.group(2))
			if start <= 0 or end <= 0:
				raise ValueError(f"Page numbers must be >= 1: '{token}'")
			if end < start:
				raise ValueError(f"Invalid range (end < start): '{token}'")
			for p in range(start, end + 1):
				page_set.add(p)
			continue
		# Single page
		if not token.isdigit():
			raise ValueError(f"Invalid token in pages spec: '{token}'")
		p = int(token)
		if p <= 0:
			raise ValueError(f"Page numbers must be >= 1: '{token}'")
		page_set.add(p)
	return sorted(page_set)


def apply_offset(pages_1_based: Sequence[int], offset: int) -> List[int]:
	"""
	Adjust user-provided 1-based page numbers by an integer offset (can be negative).
	For example, if printed page 1 is PDF page 17, use offset = +16.
	"""
	return [p + offset for p in pages_1_based]


def sanitize_filename(name: str) -> str:
	"""
	Make a filesystem-friendly filename. Keeps letters, numbers, spaces, dashes, underscores.
	"""
	name = name.strip().replace(":", " -")
	name = re.sub(r"[\\/*?\"<>|]+", " ", name)
	name = re.sub(r"\s+", " ", name)
	return name.strip()


def read_manifest_csv(manifest_path: Path, default_extension: str = ".pdf") -> List[Tuple[str, str]]:
	"""
	Read a CSV manifest with at least two columns:
	- output (or title/filename): desired output file name (without extension is fine)
	- pages: page spec string like '12-25, 30, 33-34'
	Returns a list of (output_name, pages_spec).
	"""
	rows: List[Tuple[str, str]] = []
	with manifest_path.open(newline="", encoding="utf-8-sig") as f:
		reader = csv.DictReader(f)
		lower_headers = [h.lower() for h in (reader.fieldnames or [])]
		if not lower_headers:
			raise ValueError("Manifest CSV must have headers")
		# Accept common header synonyms
		def find_col(*candidates: str) -> str:
			for c in candidates:
				if c in lower_headers:
					return c
			return ""

		output_col = find_col("output", "title", "filename", "name")
		pages_col = find_col("pages", "page_spec", "ranges")
		if not output_col or not pages_col:
			raise ValueError(
				f"Manifest must include 'output' (or title/filename) and 'pages' columns. Found: {lower_headers}"
			)
		for row in reader:
			output_name = (row.get(output_col) or "").strip()
			pages_spec = (row.get(pages_col) or "").strip()
			if not output_name or not pages_spec:
				continue
			if not output_name.lower().endswith(default_extension):
				output_name = f"{output_name}{default_extension}"
			rows.append((output_name, pages_spec))
	return rows


def extract_pages(
	input_pdf: Path,
	output_pdf: Path,
	pages_1_based_with_offset: Sequence[int],
) -> None:
	reader = PdfReader(str(input_pdf))
	total_pages = len(reader.pages)

	zero_based_indexes = []
	for p in pages_1_based_with_offset:
		index = p - 1
		if index < 0 or index >= total_pages:
			raise IndexError(
				f"Requested page {p} is out of bounds for '{input_pdf.name}' (1..{total_pages})"
			)
		zero_based_indexes.append(index)

	writer = PdfWriter()
	for idx in zero_based_indexes:
		writer.add_page(reader.pages[idx])
	output_pdf.parent.mkdir(parents=True, exist_ok=True)
	with output_pdf.open("wb") as out_f:
		writer.write(out_f)


def summarize_section(section: SectionSpec) -> str:
	pages_str = ",".join(str(p) for p in section.page_numbers_1_based)
	return f"{section.output_filename} <- pages [{pages_str}]"


def build_sections_from_manifest(manifest_path: Path, offset: int) -> List[SectionSpec]:
	entries = read_manifest_csv(manifest_path)
	sections: List[SectionSpec] = []
	for output_name, pages_spec in entries:
		base_name = sanitize_filename(Path(output_name).stem)
		final_name = f"{base_name}.pdf"
		pages = parse_pages_spec(pages_spec)
		adjusted = apply_offset(pages, offset)
		sections.append(SectionSpec(final_name, adjusted))
	return sections


def build_single_section_from_flags(title: str, pages_spec: str, offset: int) -> List[SectionSpec]:
	base_name = sanitize_filename(title or "extracted")
	final_name = f"{base_name}.pdf"
	pages = parse_pages_spec(pages_spec)
	adjusted = apply_offset(pages, offset)
	return [SectionSpec(final_name, adjusted)]


def parse_args(argv: Sequence[str]) -> argparse.Namespace:
	parser = argparse.ArgumentParser(
		description="Split a textbook PDF into smaller PDFs by page ranges."
	)
	parser.add_argument(
		"--input",
		type=Path,
		default=Path("textbook") / "GarciaMolinaUllmanWidom.pdf",
		help="Path to the source PDF (default: textbook/GarciaMolinaUllmanWidom.pdf)",
	)
	parser.add_argument(
		"--outdir",
		type=Path,
		default=Path("output"),
		help="Directory to write output PDFs (default: output/)",
	)
	parser.add_argument(
		"--manifest",
		type=Path,
		help="CSV manifest with columns: output,title or filename AND pages (e.g., 'Relational Algebra, 12-25, 30')",
	)
	parser.add_argument(
		"--title",
		type=str,
		help="Output title (used as filename) when not using --manifest",
	)
	parser.add_argument(
		"--pages",
		type=str,
		help="Page spec when not using --manifest, e.g., '12-25, 30, 33-34' (1-based)",
	)
	parser.add_argument(
		"--offset",
		type=int,
		default=0,
		help="Add this integer to all provided page numbers (useful if printed page 1 != PDF page 1).",
	)
	parser.add_argument(
		"--dry-run",
		action="store_true",
		help="Do not write files; only validate and print what would happen.",
	)
	return parser.parse_args(argv)


def main(argv: Sequence[str]) -> int:
	args = parse_args(argv)
	if not args.input.exists():
		print(f"ERROR: Input PDF not found: {args.input}", file=sys.stderr)
		return 2

	try:
		reader = PdfReader(str(args.input))
		total_pages = len(reader.pages)
	except Exception as e:
		print(f"ERROR: Unable to read input PDF '{args.input}': {e}", file=sys.stderr)
		return 2

	sections: List[SectionSpec]
	if args.manifest:
		if not args.manifest.exists():
			print(f"ERROR: Manifest not found: {args.manifest}", file=sys.stderr)
			return 2
		sections = build_sections_from_manifest(args.manifest, args.offset)
	else:
		if not args.title or not args.pages:
			print("ERROR: Provide --manifest OR both --title and --pages", file=sys.stderr)
			return 2
		sections = build_single_section_from_flags(args.title, args.pages, args.offset)

	# Validate page bounds before writing anything
	for section in sections:
		for p in section.page_numbers_1_based:
			if p < 1 or p > total_pages:
				print(
					f"ERROR: Requested page {p} is out of bounds (1..{total_pages}) for '{args.input.name}'",
					file=sys.stderr,
				)
				return 2

	print(f"Input: {args.input} (total pages: {total_pages})")
	print(f"Offset applied to inputs: {args.offset:+d}")
	print(f"Output directory: {args.outdir}")
	print("Planned sections:")
	for section in sections:
		print(f"  - {summarize_section(section)}")

	if args.dry_run:
		print("Dry run complete. No files written.")
		return 0

	# Perform extraction
	for section in sections:
		target_path = args.outdir / section.output_filename
		extract_pages(args.input, target_path, section.page_numbers_1_based)
		print(f"Wrote: {target_path}")

	return 0


if __name__ == "__main__":
	raise SystemExit(main(sys.argv[1:]))


