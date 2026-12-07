package com.example.service;

import java.util.List;
import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;

import org.springframework.stereotype.Service;

import com.example.DAO.EnseignantChercheurRepository;
import com.example.DAO.EtudiantRepository;
import com.example.DAO.MemberRepository;
import com.example.entities.EnseignantChercheur;
import com.example.entities.Etudiant;
import com.example.entities.Member;

import jakarta.persistence.EntityNotFoundException;
import lombok.AllArgsConstructor;

@Service
@AllArgsConstructor
public class MemberImpl implements IMemberService {
	private final MemberRepository memberRepository;
	private final EtudiantRepository etudiantRepository;
	private final EnseignantChercheurRepository enseignantChercheurRepository;

	@Override
	public Member addMember(Member member) {
		if (memberRepository.existsByCin(member.getCin())) {
			throw new IllegalArgumentException("A member with CIN " + member.getCin() + " already exists.");
		}
		if (memberRepository.existsByEmail(member.getEmail())) {
			throw new IllegalArgumentException("A member with email " + member.getEmail() + " already exists.");
		}
		return memberRepository.save(member);
	}

	@Override
	public void deleteMember(Long id) {
		if (!memberRepository.existsById(id)) {
			throw new EntityNotFoundException("Member with id " + id + " was not found.");
		}
		memberRepository.deleteById(id);
	}

	@Override
	public Member updateMember(Member member) {
		if (member.getId() == null || !memberRepository.existsById(member.getId())) {
			throw new EntityNotFoundException("Member with id " + member.getId() + " was not found.");
		}
		if (memberRepository.existsByCinAndIdNot(member.getCin(), member.getId())) {
			throw new IllegalArgumentException("A member with CIN " + member.getCin() + " already exists.");
		}
		if (memberRepository.existsByEmailAndIdNot(member.getEmail(), member.getId())) {
			throw new IllegalArgumentException("A member with email " + member.getEmail() + " already exists.");
		}
		return memberRepository.save(member);
	}

	@Override
	public Member findMember(Long id) {
		return memberRepository.findById(id).orElse(null);
	}

	@Override
	public List<Member> findAll() {
		return memberRepository.findAll();
	}

        @Override
        public Page<Member> findAll(Pageable pageable) {
                return memberRepository.findAll(pageable);
        }

	@Override
	public Member findByCin(String cin) {
		return memberRepository.findByCin(cin);
	}

	@Override
	public Member findByEmail(String email) {
		return memberRepository.findByEmail(email);
	}

	@Override
	public List<Member> findByNom(String nom) {
		return memberRepository.findByNomStartingWith(nom);
	}

	@Override
	public List<Etudiant> findByDiplome(String diplome) {
		return etudiantRepository.findByDiplome(diplome);
	}

	@Override
	public List<EnseignantChercheur> findByGrade(String grade) {
		return enseignantChercheurRepository.findByGrade(grade);
	}

	@Override
	public List<EnseignantChercheur> findByEtablissement(String etablissement) {
		return enseignantChercheurRepository.findByEtablissement(etablissement);
	}

	@Override
	public void affecterEtudiantToEnseignant(Long idetd, Long idens) {

		Etudiant etd = etudiantRepository.findById(idetd).get();

		EnseignantChercheur ens = enseignantChercheurRepository.findById(idens).get();

		etd.setEncadrant(ens);

		etudiantRepository.save(etd);
	}

	@Override
	public List<Etudiant> findEtudiantsByEncadrant(Long idens) {
		return etudiantRepository.findEtudiantsByEncadrantId(idens);
	}
}


