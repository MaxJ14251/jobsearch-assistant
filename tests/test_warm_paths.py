"""Plan warm-paths, phase 2 (2026-12-04): the people you know, per company.

A "People you know" section on Companies lists your contacts at each
company with the company's saved and ready jobs, and adds a contact there;
Today says at how many companies in your queue you know someone. Contacts
are typed in by you; nothing is read from anywhere and nothing is sent.
All names here are fictional."""

import unittest

from tests.test_web_documents import Sandbox, make_client


class WarmBox(unittest.TestCase):
    def setUp(self):
        self.box = Sandbox()                 # Acme (1): job 1 ready, job 2 unsaved
        self.addCleanup(self.box.cleanup)
        self.client, self.app = make_client(self.box.db, self.box.out, profile={"x": 1})
        self.csrf = self.app.state.csrf_token

    def post(self, url, **data):
        return self.client.post(url, data={"csrf": self.csrf, **data},
                                follow_redirects=False)

    def run_sql(self, *statements):
        con = self.box.connect()
        try:
            for sql in statements:
                con.execute(sql)
            con.commit()
        finally:
            con.close()

    def rows(self, sql):
        con = self.box.connect()
        try:
            return [tuple(r) for r in con.execute(sql)]
        finally:
            con.close()


class TestPeopleYouKnow(WarmBox):
    def section(self):
        page = self.client.get("/companies").text
        start = page.index('id="contacts"')
        return page[start:page.index("</section>", start)]

    def test_a_contact_added_here_shows_on_a_job_page_at_that_company(self):
        r = self.post("/companies/contact", company_id="1", name="Dana Reyes",
                      title="Support Lead", relationship="warm")
        self.assertEqual(r.status_code, 303)
        self.assertTrue(r.headers["location"].startswith("/companies?"))
        self.assertIn("#contacts", r.headers["location"])
        self.assertEqual(self.rows("SELECT name, title, company_id, relationship, "
                                   "linkedin_url FROM contacts"),
                         [("Dana Reyes", "Support Lead", 1, "warm", None)])
        self.assertIn("Dana Reyes", self.client.get("/job/1").text)

    def test_an_empty_name_or_unknown_relationship_or_company_is_refused(self):
        for data in ({"company_id": "1", "name": "  "},
                     {"company_id": "1", "name": "Dana", "relationship": "boss"},
                     {"company_id": "99", "name": "Dana"},
                     {"company_id": "x", "name": "Dana"}):
            with self.subTest(data=data):
                r = self.post("/companies/contact", **data)
                self.assertIn("bad=1", r.headers["location"])
        self.assertEqual(self.rows("SELECT COUNT(*) FROM contacts"), [(0,)])

    def test_the_section_lists_contacts_and_the_companys_queue(self):
        self.run_sql(
            "INSERT INTO companies (id,name,slug) VALUES (2,'Initech','initech')",
            "INSERT INTO jobs (id,company_id,title,url) VALUES (3,1,'Field Tech','https://x/3')",
            "INSERT INTO applications (id,job_id,status) VALUES (3,3,'applied')",
            "INSERT INTO contacts (company_id,name,title,relationship) "
            "VALUES (1,'Dana Reyes','Support Lead','warm')",
            "INSERT INTO contacts (company_id,name,relationship,archived_at) "
            "VALUES (1,'Sam Ortiz','friend','2026-11-01T00:00:00Z')")
        section = self.section()
        self.assertIn("People you know", section)
        self.assertIn("Dana Reyes", section)
        self.assertNotIn("Sam Ortiz", section)
        self.assertIn('href="/job/1"', section)           # ready
        self.assertNotIn('href="/job/3"', section)        # applied: not the queue
        self.assertNotIn('href="/job/2"', section)        # never saved
        self.assertIn('action="/companies/contact"', section)
        self.assertNotIn("linkedin", section.lower())

    def test_with_no_contacts_the_section_still_offers_the_form(self):
        section = self.section()
        self.assertIn('action="/companies/contact"', section)
        self.assertIn('<option value="1">Acme</option>', section)

    def test_a_digit_int_rejects_is_refused_not_a_server_error(self):
        # "²".isdigit() is True but int("²") raises (review, 2026-12-04).
        r = self.post("/companies/contact", company_id="²", name="Dana")
        self.assertEqual(r.status_code, 303)
        self.assertIn("bad=1", r.headers["location"])
        self.assertEqual(self.rows("SELECT COUNT(*) FROM contacts"), [(0,)])

    def test_an_aggregator_feed_is_not_offered(self):
        # Nobody works at a feed (session check, 2026-12-04: the select
        # started on one). Real employers only, by name.
        self.run_sql(
            "INSERT INTO companies (id,name,slug) VALUES (2,'(aggregator) Job Feed','feed')",
            "INSERT INTO companies (id,name,slug) VALUES (3,'Beta Works','beta')",
            "INSERT INTO jobs (id,company_id,title,url) VALUES (3,2,'Analyst','https://x/3')",
            "INSERT INTO jobs (id,company_id,title,url) VALUES (4,3,'Analyst','https://x/4')",
            "INSERT INTO applications (id,job_id,status) VALUES (3,3,'saved')",
            "INSERT INTO applications (id,job_id,status) VALUES (4,4,'saved')")
        section = self.section()
        start = section.index('name="company_id"')
        select = section[start:section.index("</select>", start)]
        self.assertNotIn("aggregator", select)
        self.assertLess(select.index(">Acme<"), select.index(">Beta Works<"))

    def test_the_route_needs_the_token(self):
        r = self.client.post("/companies/contact", data={"company_id": "1", "name": "x"})
        self.assertEqual(r.status_code, 403)
        self.assertEqual(self.rows("SELECT COUNT(*) FROM contacts"), [(0,)])


class TestTodayLine(WarmBox):
    LINE = "You know someone at"

    def test_none_shows_nothing(self):
        self.assertNotIn(self.LINE, self.client.get("/today").text)

    def test_a_contact_at_a_company_not_in_the_queue_does_not_count(self):
        self.run_sql("INSERT INTO companies (id,name,slug) VALUES (2,'Initech','initech')",
                     "INSERT INTO contacts (company_id,name) VALUES (2,'Lee Park')",
                     "INSERT INTO contacts (company_id,name,archived_at) "
                     "VALUES (1,'Sam Ortiz','2026-11-01T00:00:00Z')")
        self.assertNotIn(self.LINE, self.client.get("/today").text)

    def test_two_companies(self):
        self.run_sql(
            "INSERT INTO companies (id,name,slug) VALUES (2,'Initech','initech')",
            "INSERT INTO jobs (id,company_id,title,url) VALUES (3,2,'Analyst','https://x/3')",
            "INSERT INTO jobs (id,company_id,title,url) VALUES (4,2,'Analyst II','https://x/4')",
            "INSERT INTO applications (id,job_id,status) VALUES (3,3,'saved')",
            "INSERT INTO applications (id,job_id,status) VALUES (4,4,'saved')",
            "INSERT INTO contacts (company_id,name) VALUES (1,'Dana Reyes')",
            "INSERT INTO contacts (company_id,name) VALUES (2,'Lee Park')",
            "INSERT INTO contacts (company_id,name) VALUES (2,'Kim Lowe')")
        page = self.client.get("/today").text
        start = page.index(self.LINE)
        line = page[page.rindex("<a", 0, start):page.index("</a>", start)]
        self.assertIn("2 companies", line)
        self.assertIn('href="/companies#contacts"', line)


if __name__ == "__main__":
    unittest.main()
