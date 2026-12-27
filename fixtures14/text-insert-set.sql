USE `synthetic`;
CREATE TABLE `t` (`name` varchar(50) COLLATE utf8mb4_general_ci, `doc` text) ENGINE=InnoDB;
INSERT INTO `t` SET `name`='Anna', `doc`='{"t":"\\u201cAnna\\u201d"}';
