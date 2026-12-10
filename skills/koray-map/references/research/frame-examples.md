# Frame semantics — worked examples

Taken from the user's original Frame Semantics GPT examples. They show the expected depth,
section order and table shapes. The skill's own output adds sub-roles, an ontology tree, a
visual map and competitor coverage on top of this.

## Background (short)

| Term | Description | Example |
|---|---|---|
| Frame | Conceptual structure tied to a situation, with participants and props | Commercial_Transaction |
| Lexical Unit | Word/phrase that evokes a frame | buy, sell, purchase |
| Frame Elements | Roles/participants in the frame | Buyer, Seller, Goods, Money |
| Evocation | Activation of the frame by a word | "buy" evokes Commercial_Transaction |
| Frame-to-frame relations | Inheritance, perspective, subframe, metaphor | Giving → subframe of → Commerce |

"I bought a book from her for $10" fills Buyer (I), Seller (her), Goods (book), Money ($10).

---

## Example 1 — "Car Rental Services New Jersey"

🧠 **Frame Semantics Analysis: "Car Rental Services New Jersey"**

✅ **Primary Predicate / Lexical Unit:** Rental (object: Car; service modifier: Services;
location: New Jersey)

🧭 **Core Evoked Frame: Commercial_Rental** — temporary access to a good (a car) in exchange for
payment, under legal and contractual terms. A subtype of the broader Commerce frame.

🔍 **Semantic Table (Frame-Based)**

| Frame | Lexical Unit | Frame Elements (Roles) | Context / Description |
|---|---|---|---|
| Commercial_Rental | Rent / Rental | Renter, Rental Provider, Item_Rented, Duration, Price, Agreement | Temporary provision of a car to a customer by a company for a fee |
| Transportation_Object | Car | Vehicle Type, Capacity, Fuel Type, Brand | The car as the rented item, with physical and functional properties |
| Service_Provision | Services | Service Provider, Customer, Service Offered | Rental framed as a commercial service, not just an exchange of a good |
| Geographic_Location | New Jersey | Region, Jurisdiction, Service Area, Laws | Where the service is offered and its legal environment |
| Legal_Contractual | Agreement (implied) | Terms, Duration, Obligations, Penalties | Rental agreements, rules and insurance policies |
| Travel_Purpose (implied) | Use of car | Traveler, Destination, Purpose | Rentals tied to travel or commuting |

🧠 **Focus on Predicate: Rental**

| Frame Element | Fills In |
|---|---|
| Rental Provider | Car rental company in NJ |
| Renter / Customer | Tourist, resident or business customer |
| Item Rented | Car |
| Duration | Daily, weekly, monthly |
| Payment | Fee per day or per mile |
| Contractual Terms | Insurance, return policy, mileage limits |

🌐 **Additional Contexts and Alternate Frames**

| Related Frame | Relevance / Role |
|---|---|
| Tourism / Travel_Services | Many rentals are linked to travel |
| Online_Booking | Reservation platform and UI interactions |
| Insurance / Liability | Contracts include insurance and liability cover |
| Mobility / Transportation | Cars fill gaps where transit is limited |
| Business_Service | Corporate or logistics rentals |
| Customer_Experience | Reviews, support, convenience |

📌 **Summary Table**

| Element | Frame | Semantic Role |
|---|---|---|
| Car | Transportation_Object | Good being rented |
| Rental | Commercial_Rental | Exchange for temporary use |
| Services | Service_Provision | Rental as a professional service |
| New Jersey | Geographic_Location | Legal jurisdiction and service area |
| Renter | Commercial_Rental | Customer temporarily using the vehicle |
| Provider | Commercial_Rental | Company offering the service |

📈 **SEO Implication (Frame-Aware Structuring)** — cover: types of cars (Transportation_Object);
pricing and terms (Commercial_Rental); booking process (Online_Booking); service areas in NJ
(Geographic_Location); legal/insurance requirements (Legal_Contractual); use cases
(Travel_Purpose, Business_Service).

---

## Example 2 — "Medical Malpractice New York"

✅ **Primary Predicate:** Malpractice (Medical → domain; New York → jurisdiction)

🧭 **Core Evoked Frame: Professional_Misconduct** — a professional fails the accepted standard
of care and harms a client or patient; usually leads to legal consequences.

🔍 **Semantic Table**

| Frame | Lexical Unit | Frame Elements (Roles) | Description / Application |
|---|---|---|---|
| Professional_Misconduct | Malpractice | Professional, Standard of Care, Breach, Injured Party, Harm | A professional deviates from expected practice, causing harm |
| Medical_Procedure | Medical (modifier) | Patient, Practitioner, Treatment, Outcome, Intent | The misconduct happened in a medical setting |
| Legal_Claim | Lawsuit (implied) | Plaintiff, Defendant, Court, Damages, Burden of Proof | The legal response — a civil lawsuit |
| Jurisdiction | New York | Region, Legal Standards, Statute of Limitations, Licensing Rules | How malpractice is judged and compensated in NY |
| Harm_Causation | Injury (implied) | Cause, Effect, Liability, Severity | Link between the doctor's act and the harm |
| Ethics_and_Accountability | Professional ethics | Obligation, Negligence, Violation, Remedy | An ethical breach of duty |

🧠 **Focus on Predicate: "Malpractice"**

| Frame Element | Role in Phrase |
|---|---|
| Professional | Doctor, surgeon, nurse, provider |
| Standard of Care | What a reasonable practitioner should have done |
| Breach of Duty | Negligent or incorrect treatment |
| Injured Party | Patient harmed |
| Damage/Harm | Physical injury, trauma, financial loss |
| Accountability Mechanism | Legal action, board review, discipline |

🌐 **Related Frames:** Medical_Negligence (subtype) · Legal_Procedure (filing, discovery,
expert testimony) · Compensation_and_Damages · Insurance_Liability · Patient_Rights ·
Hospital_Administration · Expert_Testimony.

🧩 **Example Sentence with Frame Breakdown** — "The patient filed a lawsuit in New York after
suffering complications due to medical malpractice."

| Element | Frame | Role |
|---|---|---|
| The patient | Injured_Party | Victim of malpractice |
| Filed a lawsuit | Legal_Claim | Mechanism of accountability |
| Medical | Medical_Procedure | Domain of the misconduct |
| Malpractice | Professional_Misconduct | Central predicate |
| New York | Jurisdiction | Legal setting and constraints |

📈 **SEO Implication** — definition and types (Professional_Misconduct); examples and cases
(Medical_Procedure); NY claim process and timelines (Legal_Claim + Jurisdiction); patient rights
(Patient_Rights); expert witnesses and damages (Expert_Testimony + Compensation); NY statute of
limitations (Jurisdiction).

---

## Other examples in the original file (pattern only)

- "Personal Injury Lawyer New York" — predicate *Lawyer* + modifier *Personal Injury* →
  Legal_Representation, Personal_Injury (tort), Civil_Lawsuit (implied), Jurisdiction, Service
  Profession; related: Insurance Claim, Settlement Negotiation, Client Consultation.
- "IELTS Course" — predicate *Course* → Education_Teaching, Standardized_Test, Training,
  Language_Proficiency, Certification; modifier IELTS constrains domain, purpose, audience.
- "Dumpster Rental Chicago" — Commercial_Rental, Container_Object, Waste_Management,
  Geographic_Location (permits), Service_Provision (delivery/pickup), Construction_Project.
- "Waste Management Services India" — Waste_Handling_Procedure, Service_Provision,
  Regulation_and_Compliance (SWM Rules 2016), Environmental_Impact, Informal_Economy.
