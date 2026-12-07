
package com.example.controllers;

import java.util.List;

import org.springframework.data.domain.Page;
import org.springframework.data.domain.PageRequest;
import org.springframework.data.domain.Pageable;

import org.springframework.web.bind.annotation.DeleteMapping;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.PutMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestMethod;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

import com.example.entities.EnseignantChercheur;
import com.example.entities.Etudiant;
import com.example.entities.Member;
import com.example.service.IMemberService;

import lombok.AllArgsConstructor;

@RestController
@AllArgsConstructor
public class MemberRestController {

	IMemberService memberService;

	// GET: afficher tous les membres
	@RequestMapping(value = "/members", method = RequestMethod.GET)
	public List<Member> findMembers() {
		return memberService.findAll();
	}

        // GET: afficher les membres avec pagination
        @GetMapping("/members/page")
        public Page<Member> findMembersPaginated(
                        @RequestParam(defaultValue = "0") int page,
                        @RequestParam(defaultValue = "100") int size) {

                if (page < 0 || size < 1 || size > 500) {
                        throw new IllegalArgumentException("Invalid pagination parameters.");
                }

                Pageable pageable = PageRequest.of(page, size);
                return memberService.findAll(pageable);
        }

	// GET: chercher un membre par ID
	@GetMapping(value = "/members/{id}")
	public Member findOneMemberById(@PathVariable("id") Long id) {
		return memberService.findMember(id);
	}

	// GET: chercher par CIN
	@GetMapping(value = "/members/search/cin")
	public Member findOneMemberByCin(@RequestParam("cin") String cin) {
		return memberService.findByCin(cin);
	}

	// GET: chercher par email
	@GetMapping(value = "/members/search/email")
	public Member findOneMemberByEmail(@RequestParam("email") String email) {
		return memberService.findByEmail(email);
	}

	// POST: ajouter un enseignant
	@PostMapping(value = "/members/enseignant")
	public Member addMember(@RequestBody EnseignantChercheur m) {
		return memberService.addMember(m);
	}

	// POST: ajouter un étudiant
	@PostMapping(value = "/members/etudiant")
	public Member addMember(@RequestBody Etudiant e) {
		return memberService.addMember(e);
	}

	// DELETE: supprimer un membre
	@DeleteMapping(value = "/members/{id}")
	public void deleteMember(@PathVariable("id") Long id) {
		memberService.deleteMember(id);
	}

	// PUT: modifier un étudiant
	@PutMapping(value = "/members/etudiant/{id}")
	public Member updateMember(@PathVariable("id") Long id, @RequestBody Etudiant p) {

		p.setId(id);
		return memberService.updateMember(p);
	}

	// PUT: modifier un enseignant
	@PutMapping(value = "/members/enseignant/{id}")
	public Member updateMember(@PathVariable("id") Long id, @RequestBody EnseignantChercheur p) {

		p.setId(id);
		return memberService.updateMember(p);
	}

	// GET: afficher les étudiants d'un encadrant
	@GetMapping(value = "/members/enseignant/{id}/etudiants")
	public List<Etudiant> findEtudiantsByEncadrant(@PathVariable("id") Long id) {
		return memberService.findEtudiantsByEncadrant(id);
	}
}


