"""CSV export of incidents."""
import io


def incidents_to_csv(df):
    """Serialize an incidents DataFrame to CSV bytes."""
    buf = io.StringIO()
    df.to_csv(buf, index=False)
    return buf.getvalue().encode("utf-8")
