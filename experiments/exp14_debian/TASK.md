# Declared package paths in Debian Bookworm

For each English question, identify both endpoints using the catalog and report a shortest directed path.
A step goes from a package to another package named directly in one of its Depends, Pre-Depends, Recommends
or Suggests fields. Include any alternative in a list. Match exact names, ignoring version conditions and
architecture qualifiers. Combine the declarations of all available versions under the same package name.
Only names present in this catalog count. Ignore virtual providers and reverse links. Count each edge once.

Return the ordered package names and one supporting field for each adjacent pair. Any equally short path
with valid citations is acceptable. This is a metadata navigation exercise. Optional links do not imply
installation or that the named programs are compatible.

## Data

The source is the [Debian Bookworm main amd64 catalog](https://deb.debian.org/debian/dists/bookworm/main/binary-amd64/)
and its [English descriptions](https://deb.debian.org/debian/dists/bookworm/main/i18n/).
The two SHA-256 values in snapshot.json identify the source files.

- catalog.sqlite contains packages and translations with the original records in raw. Join on package and description_md5.
- questions.json contains prompts and opaque identifiers only.
- names.json gives the row order and column order of the directed SciPy CSR matrices. Use declared.npz for these questions.
  core.npz covers Depends and Pre-Depends only. recommended.npz adds Recommends. declared.npz also adds Suggests.
- The corresponding *-role.npy files contain 374-dimensional normalized structural features per node.
- passages.npy contains normalized 384-dimensional multilingual E5 small passage vectors. Each row in metadata.json
  gives the package, version, architecture, section and half-open token offsets in its English description.
  Use the query prefix expected by E5 and inner product for retrieval.
- SHA256.json lists checksums for local bundle contents. No answer keys, precomputed routes or intermediate clues are included.
