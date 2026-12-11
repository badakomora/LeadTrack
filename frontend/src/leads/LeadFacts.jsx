import { fdatetime } from "../ui";

const NOT_GIVEN = "Not given";

export default function LeadFacts({ lead }) {
  return (
    <dl className="facts">
      <div><dt>Company</dt><dd>{lead.company_name}</dd></div>
      <div><dt>Company email</dt><dd>{lead.company_email || NOT_GIVEN}</dd></div>
      <div><dt>Company phone</dt><dd>{lead.company_phone || NOT_GIVEN}</dd></div>
      <div>
        <dt>Website</dt>
        <dd>
          {lead.company_website
            ? <a href={lead.company_website} target="_blank" rel="noreferrer">{lead.company_website}</a>
            : NOT_GIVEN}
        </dd>
      </div>
      <div><dt>Industry</dt><dd>{lead.industry || NOT_GIVEN}</dd></div>
      <div><dt>Address</dt><dd>{lead.address || NOT_GIVEN}</dd></div>
      <div><dt>Contact</dt><dd>{lead.contact_name}{lead.contact_title ? `, ${lead.contact_title}` : ""}</dd></div>
      <div><dt>Contact email</dt><dd>{lead.contact_email}</dd></div>
      <div><dt>Contact phone</dt><dd>{lead.contact_phone || NOT_GIVEN}</dd></div>
      <div><dt>Lead source</dt><dd>{lead.strategy_name}</dd></div>
      <div><dt>Source details</dt><dd>{lead.strategy_details || NOT_GIVEN}</dd></div>
      <div><dt>Expected close</dt><dd>{lead.expected_close_date || "Not set"}</dd></div>
      <div><dt>Sales representative</dt><dd>{lead.owner_name}</dd></div>
      <div><dt>Created</dt><dd>{fdatetime(lead.created_at)}</dd></div>
      <div><dt>Last updated by</dt><dd>{lead.updated_by_name} · {fdatetime(lead.updated_at)}</dd></div>
    </dl>
  );
}
