"""Development-only English utterances. Within each pair: query and archive wording."""

SYMPTOMS = [
    (
        "Shoppers get charged twice for a single basket",
        "Duplicate payments appear after checkout",
    ),
    (
        "Pictures in the catalog look like broken links",
        "Product thumbnails fail to render",
    ),
    (
        "People requesting a new password never receive the email",
        "Account recovery messages are not delivered",
    ),
    (
        "Users are logged out whenever they reload the page",
        "Refreshing the browser invalidates the session",
    ),
    (
        "Prices change to dollars for buyers in Japan",
        "The shop displays prices in the wrong regional currency",
    ),
    (
        "Items are shown for sale even after the last unit ships",
        "Availability badges report sold-out products as in stock",
    ),
    (
        "Finding a product by typing its full name gives zero matches",
        "Keyword searches return empty results for valid titles",
    ),
    (
        "Customers can still apply vouchers past their end date",
        "Expired discount codes remain valid",
    ),
    (
        "The parcel map has not moved since yesterday",
        "Shipment tracking positions stop updating",
    ),
    (
        "Support agents cannot open the files attached by customers",
        "Help desk case uploads are unreadable",
    ),
    (
        "The checkout page quotes free delivery to every address",
        "Shipping fees always come out to zero",
    ),
    (
        "Customers see other people's purchase histories",
        "Order lists leak across accounts",
    ),
]

SIGNALS = [
    ("a surge of messages waiting for a worker", "the job queue backlog grows rapidly"),
    (
        "connections close while the secure handshake is in progress",
        "TLS negotiation ends abruptly",
    ),
    (
        "machines disagree about the current time",
        "clock drift across hosts exceeds tolerance",
    ),
    (
        "every slot for a database session is taken",
        "the SQL connection pool is exhausted",
    ),
    ("the disk has run out of free space", "storage volume capacity is depleted"),
    ("host names cannot be converted to network addresses", "DNS lookups fail"),
    (
        "the secondary database trails the primary by minutes",
        "replication lag exceeds the threshold",
    ),
    (
        "traffic is being refused for exceeding request quotas",
        "the gateway is rate limiting clients",
    ),
    (
        "a server certificate is past its validity date",
        "the endpoint presents an expired TLS certificate",
    ),
    (
        "processes are repeatedly killed for using too much memory",
        "the kernel reports out-of-memory terminations",
    ),
    (
        "the time to read cached objects has spiked",
        "cache access latency is unusually high",
    ),
    ("a sharp increase in packets that never arrive", "network loss is elevated"),
]

ACTIONS = [
    ("return to the prior software release", "Rolled back the deployment"),
    ("discard all entries in the shared cache", "Flushed the common caching layer"),
    ("send requests to the standby region", "Failed traffic over to the backup site"),
    ("issue replacement access keys", "Rotated the API credentials"),
    ("temporarily suspend background processing", "Paused asynchronous jobs"),
    (
        "rebuild the search index from scratch",
        "Reindexed the entire document collection",
    ),
    ("increase the number of application replicas", "Scaled out the service instances"),
    ("turn off the experimental feature", "Disabled the beta functionality flag"),
    ("load the last known good configuration", "Restored previously working settings"),
    (
        "retry all messages quarantined after delivery failures",
        "Replayed the dead letter queue",
    ),
    ("restart the edge proxy", "Relaunched the perimeter reverse proxy"),
    (
        "prevent writes while keeping reads available",
        "Switched the system to read-only mode",
    ),
]
