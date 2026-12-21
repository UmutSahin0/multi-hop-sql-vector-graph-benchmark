"""Handwritten starting topics. Used only for authoring and independent verification."""

import json
import random
from collections import Counter

from protocol import HERE, dates

TOPICS = {
    9092: "finding network geolocation feeds",
    8954: "preventing replay with OCSP nonces",
    8941: "structured HTTP header values",
    9105: "managing TACACS+ with YANG",
    9280: "how RFC editing is organized",
    7719: "the terminology used in DNS",
    7550: "handling several stateful DHCPv6 options at once",
    7238: "permanent web redirects with status 308",
    7001: "reporting message authentication outcomes in email headers",
    6490: "locating trust anchors for RPKI",
    6635: "the roles in the RFC editorial process",
    6577: "registering SPF results for email authentication",
    3160: "getting started at the IETF",
    2929: "how IANA allocates DNS parameters",
    2632: "managing certificates in S/MIME",
    1425: "extending the SMTP service",
    1284: "monitoring Ethernet interfaces with managed objects",
    1134: "carrying different protocols across point-to-point connections",
    1131: "OSPF routing",
    1081: "retrieving mail with POP3",
    1539: "advice for first-time IETF attendees",
    2027: "selecting and recalling IAB and IESG members",
    772: "delivering electronic mail between hosts",
    172: "transferring files across the network",
    211: "ARPA network mailing lists",
    1391: "attending an IETF meeting for the first time",
    880: "the official list of protocols",
    840: "the official protocol list",
    95: "how the NIC distributed working group memos",
    604: "assignments of link numbers",
    503: "the list of socket numbers",
}
for number in (2900, 2800, 2700, 2600, 2500, 2400, 2300, 2200, 2000, 1920, 1880, 1800, 1780, 1720, 1610):
    TOPICS[number] = "the official Internet protocol standards list"
for number in (960, 943, 923, 900, 870, 820, 790, 776, 770, 762, 758, 755, 750, 739):
    TOPICS[number] = "the registry of assigned protocol numbers"


def prepare(db, records):
    # Derive the reference from the newer record's forward field, independently
    # of the reverse lookup used by the SQL and vector backends.
    import networkx as nx

    graph = nx.DiGraph()
    graph.add_nodes_from(records)
    graph.add_edges_from(
        (old, new)
        for new, (_, _, links) in records.items()
        for old in links["obsoletes"]
        if old in records
    )
    published = dates(db)
    counts = Counter(published.values())
    questions, key = [], {}
    topics = list(TOPICS.items())
    random.Random(172).shuffle(topics)
    for i, (number, topic) in enumerate(topics, 1):
        doc = f"RFC{number}"
        date = published[doc]
        path = [doc]
        while graph.out_degree(path[-1]):
            children = list(graph.successors(path[-1]))
            if len(children) != 1 or children[0] in path:
                raise ValueError(f"Ambiguous succession for {doc}")
            path.append(children[0])
        if len(path) < 2 or len(path) > 21:
            raise ValueError(doc)
        ref = f"Q{i:03}"
        question = "Which RFC ultimately superseded {}? Please include the full replacement history."
        questions.append(
            {
                "id": ref,
                "topic": question.format(f"the {date} memo on {topic}"),
                "number": question.format(f"RFC {number}"),
            }
        )
        key[ref] = {"hops": len(path) - 1, "path": path, "month_size": counts[date]}
    if len(key) != 60 or {v["hops"] for v in key.values()} != set(range(1, 21)):
        raise ValueError("Unexpected depth distribution")
    return questions, key


def make(verify):
    from archive import load

    db, records = load()
    questions, key = prepare(db, records)
    db.close()
    for name, obj in [("questions", questions), ("key", key)]:
        file = HERE / (name + ".json")
        if verify:
            if json.loads(file.read_text(encoding="utf8")) != obj:
                raise ValueError(file)
        else:
            with file.open("x", encoding="utf8") as f:
                f.write(json.dumps(obj, indent=2) + "\n")
    print(len(key), "cases", Counter(row["hops"] for row in key.values()))
