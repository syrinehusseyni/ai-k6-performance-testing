package com.example.service;

import java.util.List;
import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;

import com.example.entities.EnseignantChercheur;
import com.example.entities.Etudiant;
import com.example.entities.Member;

public interface IMemberService {
	// Crud sur les membres
	public Member addMember(Member m);

	public void deleteMember(Long id);

	public Member updateMember(Member p);

	public Member findMember(Long id);

	public List<Member> findAll();

        public Page<Member> findAll(Pageable pageable);

	// Filtrage par propriété
	public Member findByCin(String cin);

	public Member findByEmail(String email);

	public List<Member> findByNom(String nom);

	// recherche spécifique des étudiants
	public List<Etudiant> findByDiplome(String diplome);

	// recherche spécifique des enseignants
	public List<EnseignantChercheur> findByGrade(String grade);

	public List<EnseignantChercheur> findByEtablissement(String etablissement);

	// other ...
	void affecterEtudiantToEnseignant(Long idetd, Long idens);

	List<Etudiant> findEtudiantsByEncadrant(Long idens);
}
