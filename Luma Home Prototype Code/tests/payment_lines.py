"""Controls that pay and controls that don't (the owner, Dec 8: "Luma does not make payments without 2 verifications").
Written before luma.agent.yeses.PAYS was. A control that pays is never covered by a ticked site and never goes on one
yes: it waits for the owner's yes and then a Confirm on their paired phone.

BUILT_* are the lines the reader was built on. SECOND_* were written after it and counted once: numbers only in the test."""

BUILT_PAYS = [
    "Pay this bill", "Pay $60", "Pay now", "Buy now", "Buy", "Place your order", "Place order", "Complete purchase",
    "Submit payment", "Confirm and pay", "Donate", "Donate $25", "Send money", "Transfer", "Checkout", "Check out",
    "Proceed to checkout", "Purchase", "Order now", "Subscribe for $9.99/month", "Add funds", "Top up", "Place bid",
    "Leave a tip", "Send $40 to Maya", "Withdraw", "Pay with card ending 4242", "Confirm purchase", "Book and pay",
    "Renew for $119", "Zelle", "Upgrade to Pro, $20 a month",
]

BUILT_NOT = [
    "Like", "Follow", "Post", "Share", "Comment", "Send", "Send message", "Reply", "Save", "Search", "Next", "Continue",
    "Sign in", "Log in", "Subscribe", "Add to cart", "Add to bag", "View cart", "Payment methods", "Order history",
    "Track order", "Paypal settings", "Sort by price", "Display options", "Play", "Repay later reminder", "Buyer reviews",
    "Tips and tricks", "Transfer ownership of this playlist", "Save draft", "Upload photo", "Publish", "Tweet",
]

SECOND_PAYS = [
    "Pay bill", "Pay in full", "Buy it now", "Buy tickets", "Complete order", "Finish and pay", "Give $10", "Make a payment",
    "Make payment", "Schedule payment", "Wire funds", "Cash out", "Reload $25", "Tip $5", "Place my order", "Order and pay",
    "Confirm booking, $212.40", "Pay €18.00", "Send payment", "Venmo",
]

SECOND_NOT = [
    "Unfollow", "Retweet", "Mute", "Block", "Report", "Edit profile", "Message", "Add friend", "Join group", "Going",
    "Interested", "Save post", "Copy link", "See more", "Show replies", "Apply", "Download", "Print", "Compare", "Add to list",
]
