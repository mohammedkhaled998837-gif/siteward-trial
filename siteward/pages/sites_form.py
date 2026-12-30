"""Site / establishment form rendering."""

from .common import PageMixin, Row, esc


class SitesFormMixin(PageMixin):
    def _site_form(self, site: Row | None = None) -> str:
        s: Row | dict[str, str] = site or {}

        def val(k: str) -> str:
            return esc(s[k]) if site else ""

        sizes = [
            ("", "— choose —"),
            ("1", "Fewer than 20 employees"),
            ("21", "20–99 employees"),
            ("22", "100–249 employees"),
            ("3", "250 or more employees"),
        ]
        types = [
            ("", "— choose —"),
            ("1", "Not a government entity"),
            ("2", "State government"),
            ("3", "Local government"),
        ]

        def opts(pairs: list[tuple[str, str]], current: str) -> str:
            return "".join(
                f"<option value='{v}'{' selected' if v == current else ''}>{t}</option>"
                for v, t in pairs
            )

        est = str(s["is_establishment"]) if site else ""
        return f"""
        <label>Site / establishment name</label>
        <input name='name' required value='{val("name")}'>
        <label>Street address (no PO Box)</label>
        <input name='street_address' value='{val("street_address")}'>
        <div class='grid'><div><label>City</label>
        <input name='city' value='{val("city")}'></div>
        <div><label>State (2 letters)</label>
        <input name='state' maxlength='2' value='{val("state")}'></div>
        <div><label>ZIP (5 or 9 digits)</label>
        <input name='zip' value='{val("zip")}'></div></div>
        <div class='grid'><div><label>NAICS code (6 digits)</label>
        <input name='naics_code' maxlength='6' value='{val("naics_code")}'></div>
        <div><label>Industry description</label>
        <input name='industry_description' value='{val("industry_description")}'></div>
        <div><label>EIN (9 digits)</label>
        <input name='ein_number' value='{val("ein_number")}'></div></div>
        <label>Size — most employees at any point in the year</label>
        <select name='size_code'>{opts(sizes, s["size_code"] if site else "")}</select>
        <label>Establishment type</label>
        <select name='establishment_type'>{
            opts(types, s["establishment_type"] if site else "")
        }</select>
        <label>Is this site its own establishment for OSHA recordkeeping
        (1904.30)? Separate 300/300A records are kept per establishment,
        so this is your determination to make, not a default.</label>
        <select name='is_establishment' required>
          <option value=''>— choose —</option>
          <option value='1'{
            " selected" if est == "1" else ""
        }>Yes — its own establishment</option>
          <option value='0'{
            " selected" if est == "0" else ""
        }>No — part of another establishment</option>
        </select>
        <label>First month of operation (opening date)</label>
        <input type='date' name='opened_date' required
        value='{val("opened_date")}'>
        <label>Expected duration of this establishment (1904.30)</label>
        <select name='expected_duration' required>
          <option value=''>— choose —</option>
          <option value='one_year_or_longer'{
            " selected"
            if site and s["expected_duration"] == "one_year_or_longer"
            else ""
        }>
            Expected to operate one year or longer</option>
          <option value='short_term'{
            " selected" if site and s["expected_duration"] == "short_term" else ""
        }>
            Short-term establishment</option>
        </select>
        <label>300 Log arrangement (1904.30: a separate log for each
        establishment expected to operate one year or longer; a
        short-term establishment's records may be kept with another
        establishment's)</label>
        <select name='log_arrangement' required>
          <option value=''>— choose —</option>
          <option value='own_log'{
            " selected" if site and s["log_arrangement"] == "own_log" else ""
        }>
            Its own 300 Log</option>
          <option value='shared_log'{
            " selected" if site and s["log_arrangement"] == "shared_log" else ""
        }>
            Shared log (short-term only)</option>
        </select>
        <label>If shared, whose log are its records kept with?</label>
        <input name='shared_log_with' value='{val("shared_log_with")}'>"""
